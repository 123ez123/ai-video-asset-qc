import { expect, test } from '@playwright/test';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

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
