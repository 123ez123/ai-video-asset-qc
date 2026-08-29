import { expect, test } from '@playwright/test';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

test.use({ acceptDownloads: true });

function makeDirtyImage(file: string, seed: number) {
  const code = `
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
rng=np.random.default_rng(${seed})
base=np.full((256,256,3),150,dtype=np.int16)
checker=((np.indices((256,256)).sum(axis=0) % 2) * 75 - 25).astype(np.int16)
noise=rng.normal(0,38,(256,256,1)).astype(np.int16)
arr=np.clip(base + checker[...,None] + noise,0,255).astype(np.uint8)
img=Image.fromarray(arr)
draw=ImageDraw.Draw(img)
draw.rectangle((42,42,210,210), outline=(255,255,255), width=8)
img=img.filter(ImageFilter.UnsharpMask(radius=1, percent=220, threshold=0))
img.save(r"${file}")
`;
  execFileSync('python3', ['-c', code]);
}

test('browser can upload assets and show QC result', async ({ page }) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'qc-e2e-'));
  const asset = path.join(dir, '角色_UI.png');
  const master = path.join(dir, 'master.png');
  const value = 90 + Math.floor(Math.random() * 80);
  const code = `
from PIL import Image
import numpy as np
arr=np.full((96,96,3),${value},dtype=np.uint8)
arr[12:36,20:70]=${Math.min(value + 30, 240)}
Image.fromarray(arr).save(r"${asset}")
Image.fromarray(np.full((96,96,3),120,dtype=np.uint8)).save(r"${master}")
`;
  execFileSync('python3', ['-c', code]);

  await page.goto('/');
  await page.locator('input[type=file]').nth(2).setInputFiles(master);
  await page.locator('input[type=file]').first().setInputFiles(asset);
  await page.getByRole('button', { name: /开始分析/ }).click();
  await expect(page.getByRole('cell', { name: '角色_UI.png' })).toBeVisible({ timeout: 15000 });
  await expect(page.getByText(/\/ 100/).first()).toBeVisible();
});

test('browser can preview and download a reconstruction pack', async ({ page }) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'qc-recon-e2e-'));
  const asset = path.join(dir, '脏图_单张.png');
  makeDirtyImage(asset, 41);

  await page.goto('/');
  await page.locator('input[type=file]').first().setInputFiles(asset);
  await page.getByRole('button', { name: /开始分析/ }).click();
  await expect(page.getByRole('cell', { name: '脏图_单张.png' })).toBeVisible({ timeout: 20000 });

  const generateButton = page.getByRole('button', { name: /生成重建辅助图/ });
  if (await generateButton.isVisible()) {
    await generateButton.click();
  }
  await expect(page.getByText('重建参考图', { exact: true })).toBeVisible({ timeout: 20000 });

  const resultPanel = page.getByRole('complementary');
  for (const name of ['平涂', '线稿', '白模参考']) {
    await resultPanel.getByRole('button', { name, exact: true }).click();
    await expect(resultPanel.getByRole('button', { name, exact: true })).toBeVisible();
  }
  const depthButton = resultPanel.getByRole('button', { name: /AI 深度|明暗参考/ });
  await depthButton.click();
  await expect(depthButton).toBeVisible();

  const single = page.waitForEvent('download');
  await page.getByText('单张下载 / 备用 ZIP').click();
  await page.getByRole('link', { name: /下载平涂/ }).click();
  expect((await single).suggestedFilename()).toMatch(/flat|png/i);

  await page.getByRole('button', { name: /复制图片/ }).click();
  await expect(page.getByText(/已复制图片|已复制图片地址|当前浏览器不支持复制|复制失败/)).toBeVisible();

  const pack = page.waitForEvent('download');
  await page.getByRole('link', { name: /备用 ZIP/ }).first().click();
  expect((await pack).suggestedFilename()).toMatch(/reconstruction_pack\.zip$/);
});

test('browser can batch generate and download reconstruction packs', async ({ page }) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'qc-recon-batch-e2e-'));
  const first = path.join(dir, '脏图_A.png');
  const second = path.join(dir, '脏图_B.png');
  makeDirtyImage(first, 101);
  makeDirtyImage(second, 202);

  await page.goto('/');
  await page.locator('input[type=file]').first().setInputFiles([first, second]);
  await page.getByRole('button', { name: /开始分析/ }).click();
  await expect(page.getByRole('cell', { name: '脏图_A.png' })).toBeVisible({ timeout: 25000 });
  await expect(page.getByRole('cell', { name: '脏图_B.png' })).toBeVisible({ timeout: 25000 });

  await page.getByRole('button', { name: /批量生成重建包/ }).click();
  await expect(page.getByRole('button', { name: /保存全部到文件夹/ })).toBeVisible({ timeout: 30000 });

  const batchExports = page.locator('section.recon-exports');
  const allPacks = page.waitForEvent('download');
  await batchExports.getByRole('link', { name: /备用 ZIP/ }).click();
  expect((await allPacks).suggestedFilename()).toMatch(/reconstruction_packs\.zip$/);
});
