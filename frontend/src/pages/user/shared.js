export const MOCK = '功能未完成，暂时 Mock';
export const categoryNames = { general: '其他', idphoto: '证件照', professional: '职业照', portrait: '艺术写真', avatar: '头像', graduation: '毕业照', children: '儿童照', background: '背景素材' };
// F28 订单状态文案与后端 services/order_flow.py 的 ORDER_STATUS_LABELS 保持一致
export const statusNames = { pending: '待支付', paid: '已支付', producing: '制作中', delivered: '已交付', after_sale: '售后中', refunded: '已退款', cancelled: '已取消' };
export const orderFlow = [['pending', '待支付'], ['paid', '已支付'], ['producing', '制作中'], ['delivered', '已交付']];
export const afterSaleNames = { refund: '退款', redo: '重做', complaint: '投诉' };
export const afterSaleStatusNames = { pending: '待处理', processing: '处理中', approved: '已通过', rejected: '已驳回', done: '已完成' };
export const paymentStatusNames = { created: '已创建', pending: '支付中', success: '支付成功', failed: '支付失败', unknown: '待确认' };
export const labelCategory = value => categoryNames[value] || value || '其他';
export const money = value => Number(value || 0).toFixed(2);
export const errorText = error => typeof error === 'string' ? error : error?.message || '请求失败，请稍后重试';
export const clock = value => value ? String(value).slice(0, 19).replace('T', ' ') : '—';
