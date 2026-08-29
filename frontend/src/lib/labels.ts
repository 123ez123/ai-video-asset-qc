export function statusLabel(status: string) {
  return {
    PASS: '通过',
    REVIEW: '需复查',
    FAIL: '不通过',
    WARNING: '警告',
    NA: '无数据',
    ALL: '全部',
    NONE: '不需要',
    OPTIONAL: '可选',
    RECOMMENDED: '建议',
    STRONGLY_RECOMMENDED: '强烈建议',
    NOT_STARTED: '未生成',
    NOT_NEEDED: '不需要',
    COMPLETED: '已完成',
    PARTIAL: '部分完成',
    FAILED: '失败',
    GENERATING: '生成中',
  }[status] || status;
}
