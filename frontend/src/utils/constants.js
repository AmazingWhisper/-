export const categories = { service: '服务态度', facility: '设施设备', environment: '环境卫生', management: '管理制度', teaching: '教学管理', logistics: '后勤服务', other: '其他' }
export const sentiments = { positive: '正面', neutral: '中性', negative: '负面' }
export const statuses = { pending: '待分派', assigned: '已分派', processing: '处理中', resolved: '已解决', closed: '已关闭', rejected: '已驳回' }
export const priorities = { low: '低', medium: '中', high: '高', urgent: '紧急' }
export const feedbackTypes = { complaint: '投诉', suggestion: '建议', praise: '表扬', inquiry: '咨询' }
export const sources = { web: '网页提交', phone: '电话反馈', email: '电子邮件', onsite: '现场登记', other: '其他' }
export const roles = { admin: '管理员', handler: '处理员', user: '普通用户' }
export const actionLabels = { assign: '分派', start: '开始处理', resolve: '解决', close: '关闭', reject: '驳回', reopen: '重开' }
export const label = (map, value) => map[value] || value || '—'
export const tagType = value => ({ negative: 'danger', urgent: 'danger', high: 'warning', pending: 'warning', processing: 'primary', resolved: 'success', closed: 'info', rejected: 'danger', positive: 'success' })[value] || 'info'
export const formatDate = value => value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '—'
export const percent = value => `${(Number(value || 0) * 100).toFixed(1)}%`
