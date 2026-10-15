export const MOCK = '功能未完成，暂时 Mock';
export const categoryNames = { general: '其他', idphoto: '证件照', professional: '职业照', portrait: '艺术写真', avatar: '头像', graduation: '毕业照', children: '儿童照', background: '背景素材' };
export const statusNames = { pending: '待支付', paid: '已支付', delivered: '已交付' };
export const labelCategory = value => categoryNames[value] || value || '其他';
export const money = value => Number(value || 0).toFixed(2);
export const errorText = error => typeof error === 'string' ? error : error?.message || '请求失败，请稍后重试';
