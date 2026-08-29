export function statusLabel(status: string) {
  return {
    PASS: '通过',
    REVIEW: '需复查',
    FAIL: '不通过',
    WARNING: '警告',
    NA: '无数据',
    ALL: '全部',
  }[status] || status;
}
