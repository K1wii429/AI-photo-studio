import { LayoutDashboard, Users, Images, ShoppingBag, ShieldCheck, ChartNoAxesColumn, ScrollText } from 'lucide-vue-next';

export const MOCK = '功能未完成，暂时 Mock';
export const nav = [
  ['dashboard', '工作概览', LayoutDashboard], ['users', '用户管理', Users],
  ['templates', '风格模板', Images], ['orders', '订单管理', ShoppingBag],
  ['review', '内容审核', ShieldCheck], ['analytics', '数据统计', ChartNoAxesColumn],
  ['logs', '操作日志', ScrollText],
];
export const categories = { idphoto: '证件照', professional: '职业照', portrait: '写真', avatar: '头像', graduation: '毕业照', children: '儿童照', background: '背景素材', general: '其他' };
export const demoOrders = [
  { id: 'MOCK-001', title: '职业形象 · 高清数字版', img: '/images/professional-reference.png', price: 29, status: '已支付', createdAt: '示例日期' },
  { id: 'MOCK-002', title: '自然写真 · 精修服务', img: '/images/portrait-reference.png', price: 59, status: '制作中', createdAt: '示例日期' },
];
