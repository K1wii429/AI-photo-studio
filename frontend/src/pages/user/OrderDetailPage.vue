<script setup>
import { ref, computed } from 'vue';
import { useRoute } from 'vue-router';
import { session, request, useRemote, saveOrderDownload } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import { money, clock, orderFlow, statusNames, afterSaleNames, afterSaleStatusNames, paymentStatusNames } from './shared';
import Heading from './Heading.vue';
import Notice from './Notice.vue';
import RemoteState from './RemoteState.vue';
import AuthRequired from './AuthRequired.vue';
import Dialog from './Dialog.vue';

// F28 订单详情 / F29 支付 / F30 交付下载 / F33 售后，全部走真实接口
const route = useRoute();
const remote = useRemote(() => session.loggedIn ? '/orders/' + route.params.id : null);
const order = computed(() => remote.data);
const title = computed(() => order.value?.work_title || '作品 #' + order.value?.work_id);
const specText = computed(() => { const spec = order.value?.spec || {}; return [spec.spec, spec.background].filter(Boolean).join(' / ') || '默认规格'; });
const progress = computed(() => orderFlow.findIndex(([code]) => code === order.value?.status));
const openTicket = computed(() => (order.value?.after_sales || []).find(item => ['pending', 'processing'].includes(item.status)));
const hasPendingPayment = computed(() => (order.value?.payments || []).some(item => item.can_confirm));
const inFlow = computed(() => orderFlow.some(([code]) => code === order.value?.status));
const headline = computed(() => ({ pending: '让好照片成为你的。', paid: '你的高清作品等待交付。', producing: '正在为你精修，请稍候。', delivered: '作品已准备好。', after_sale: '售后处理中，我们会尽快回复。', refunded: '订单已退款。', cancelled: '订单已取消。' }[order.value?.status] || '订单状态已更新。'));

const dialog = ref(''), busy = ref(false), error = ref(''), message = ref('');
const outcome = ref('success'), afterSaleType = ref('refund'), reason = ref('');
const dialogTitle = computed(() => ({ pay: '确认模拟支付？', deliver: '确认电子交付？', cancel: '确认取消订单？', 'after-sale': '提交售后申请' }[dialog.value] || ''));

async function submit() {
  const id = order.value.id;
  busy.value = true; error.value = ''; message.value = '';
  try {
    if (dialog.value === 'pay') {
      const payment = await request(`/orders/${id}/pay`, { method: 'POST', body: { outcome: outcome.value } });
      message.value = payment.status === 'success' ? '支付成功（模拟支付，未真实扣款）' : `${payment.status_label}：${payment.fail_reason}`;
    } else if (dialog.value === 'deliver') {
      await request(`/orders/${id}/deliver`, { method: 'POST' });
      message.value = '作品已交付，可下载高清文件';
    } else if (dialog.value === 'cancel') {
      await request(`/orders/${id}/cancel`, { method: 'POST' });
      message.value = '订单已取消';
    } else {
      const ticket = await request(`/orders/${id}/after-sales`, { method: 'POST', body: { type: afterSaleType.value, reason: reason.value.trim() } });
      message.value = `售后申请已提交（${ticket.type_label} · ${ticket.status_label}）`;
      reason.value = '';
    }
    dialog.value = '';
    await remote.reload();
  } catch (e) { error.value = e; } finally { busy.value = false; }
}
async function download() {
  busy.value = true; error.value = '';
  try { await saveOrderDownload(order.value.id, order.value.order_no); message.value = '高清文件已下载，订单历史中可随时再次下载'; }
  catch (e) { error.value = e; } finally { busy.value = false; }
}
function open(value) { error.value = ''; dialog.value = value; }
</script>

<template>
  <AuthRequired v-if="!session.loggedIn" :ready="session.ready" />
  <main v-else-if="!order" class="page user-page">
    <RemoteState :remote="remote" />
    <h1 v-if="!remote.loading && !remote.error">没有找到这个订单</h1>
    <RouterLink to="/orders" class="button primary">返回订单</RouterLink>
  </main>
  <main v-else class="page user-page">
    <RouterLink class="muted" to="/orders">← 返回订单</RouterLink>
    <Heading eyebrow="ORDER DETAILS" title="你的影像，正在抵达。">订单 {{ order.order_no }}</Heading>
    <Notice :error="error" :message="message" />
    <RemoteState :remote="remote" />
    <div class="user-detail-grid">
      <section class="panel user-order-summary">
        <PrivateImage v-if="order.work_image_path" :src="order.work_image_path" :alt="title" />
        <div>
          <span class="badge">{{ order.status_label }}</span>
          <h2>{{ title }}</h2>
          <p class="muted">{{ order.item_name }} · {{ specText }} · {{ order.quantity }} 份</p>
          <p class="user-amount">¥{{ money(order.amount) }}</p>
          <p v-if="order.discount_amount > 0" class="muted">原价 ¥{{ money(order.original_amount) }} · 已优惠 ¥{{ money(order.discount_amount) }}{{ order.coupon_code ? '（优惠码 ' + order.coupon_code + '）' : '' }}{{ order.spec?.discount_detail ? ' · ' + order.spec.discount_detail : '' }}</p>
          <p class="muted">高清数字文件 · 在线交付 · 已下载 {{ order.download_count }} 次{{ order.delivered_at ? ' · 交付于 ' + clock(order.delivered_at) : '' }}</p>
        </div>
      </section>
      <section class="panel user-next">
        <p class="eyebrow">NEXT STEP</p>
        <h2>{{ headline }}</h2>
        <p class="notice">支付方式：模拟支付（channel=mock），不会真实扣款；支付宝沙箱通道已预留但尚未配置商户参数。收款与交付记录都保存在服务端。</p>
        <div class="row-actions">
          <button v-if="order.can_pay" :disabled="busy" class="button primary" @click="open('pay')">模拟支付 ¥{{ money(order.amount) }}</button>
          <button v-if="order.can_deliver && order.status !== 'delivered'" :disabled="busy" class="button primary" @click="open('deliver')">确认电子交付</button>
          <button v-if="order.can_download" :disabled="busy" class="button primary" @click="download">下载高清作品</button>
          <button v-if="order.can_cancel" :disabled="busy" class="button secondary" @click="open('cancel')">取消订单</button>
          <button v-if="order.can_after_sale && !openTicket" :disabled="busy" class="button secondary" @click="open('after-sale')">申请退款 / 重做 / 投诉</button>
          <RouterLink class="button secondary" to="/help">订单帮助</RouterLink>
        </div>
      </section>
    </div>
    <section class="panel user-progress">
      <h2>订单进度</h2>
      <div class="user-steps"><div v-for="([code, name], i) in orderFlow" :key="code" :class="{ done: progress >= i }"><span>{{ i + 1 }}</span><strong>{{ name }}{{ code === 'paid' ? '（模拟）' : '' }}</strong></div></div>
      <p v-if="!inFlow" class="notice">当前状态：{{ statusNames[order.status] || order.status }}。</p>
    </section>
    <section class="panel user-section">
      <div class="management-section-heading"><h2>支付记录</h2><span class="muted">{{ order.payments.length }} 次尝试</span></div>
      <div v-for="payment in order.payments" :key="payment.id" class="management-metric-row">
        <span>{{ payment.payment_no }} · {{ clock(payment.created_at) }}{{ payment.fail_reason ? ' · ' + payment.fail_reason : '' }}</span>
        <strong>{{ paymentStatusNames[payment.status] || payment.status_label }} · ¥{{ money(payment.amount) }}</strong>
      </div>
      <p v-if="!order.payments.length" class="muted">还没有支付记录。</p>
      <p v-if="hasPendingPayment" class="notice">存在待确认的支付结果，可由工作人员在后台对账确认；本页刷新即可查询最新状态。</p>
    </section>
    <section v-if="order.after_sales.length" class="panel user-section">
      <div class="management-section-heading"><h2>售后记录</h2><span class="muted">{{ order.after_sales.length }} 条</span></div>
      <div v-for="ticket in order.after_sales" :key="ticket.id" class="management-metric-row">
        <span>{{ afterSaleNames[ticket.type] || ticket.type }} · {{ ticket.reason }}{{ ticket.resolution ? ' · ' + ticket.resolution : '' }}</span>
        <strong>{{ afterSaleStatusNames[ticket.status] || ticket.status_label }}</strong>
      </div>
    </section>
    <Dialog v-if="dialog" :title="dialogTitle" @close="!busy && (dialog = null)">
      <form @submit.prevent="submit">
        <template v-if="dialog === 'pay'">
          <p class="notice">模拟支付会真实写入一条支付流水。可以选择结果来验证“异常或待确认状态可以查询”。</p>
          <label class="field">支付结果<select v-model="outcome"><option value="success">支付成功</option><option value="failed">支付失败</option><option value="unknown">待确认（回调未达）</option></select></label>
        </template>
        <template v-else-if="dialog === 'after-sale'">
          <label class="field">售后类型<select v-model="afterSaleType"><option value="refund">退款</option><option value="redo">重做</option><option value="complaint">投诉</option></select></label>
          <label class="field">问题说明<textarea v-model="reason" required minlength="2" maxlength="1000" placeholder="请描述具体问题，便于工作人员处理" /></label>
        </template>
        <p v-else-if="dialog === 'cancel'" class="muted">取消后订单进入“已取消”，需要重新下单。</p>
        <p v-else class="muted">交付后可在订单历史中随时再次下载高清成片。</p>
        <Notice :error="error" />
        <div class="row-actions">
          <button type="button" class="button secondary" :disabled="busy" @click="dialog = null">取消</button>
          <button class="button primary" :disabled="busy || (dialog === 'after-sale' && reason.trim().length < 2)">{{ busy ? '处理中…' : '确认' }}</button>
        </div>
      </form>
    </Dialog>
  </main>
</template>
