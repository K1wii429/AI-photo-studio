import { LayoutDashboard, Users, Images, ShoppingBag, ShieldCheck, ChartNoAxesColumn, ScrollText } from 'lucide-vue-next';

// 管理端分区（F31–F36 各有一个真实接口分区，见 AdminPage.vue 的 sections 映射）
export const nav = [
  ['dashboard', '工作概览', LayoutDashboard], ['users', '用户管理', Users],
  ['templates', '风格模板', Images], ['orders', '订单管理', ShoppingBag],
  ['review', '内容审核', ShieldCheck], ['analytics', '数据统计', ChartNoAxesColumn],
  ['logs', '操作日志', ScrollText],
];
export const categories = { idphoto: '证件照', professional: '职业照', portrait: '写真', avatar: '头像', graduation: '毕业照', children: '儿童照', background: '背景素材', general: '其他' };
