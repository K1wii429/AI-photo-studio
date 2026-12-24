<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import { ArrowRight, CheckCircle2, CreditCard, Headphones, MessageSquare, Send, X } from 'lucide-vue-next';
import { request, session } from '../live/api';
import { money, statusNames } from '../pages/user/shared';

const route = useRoute();
const open = ref(false);
const tab = ref('feedback');
const chatBox = ref(null);
const sending = ref(false);
const loadingOrders = ref(false);
const error = ref('');

// Feedback form state
const category = ref('order');
const orderNo = ref('');
const content = ref('');
const contact = ref('');

// Simulated live chat stream & persisted ticket history
const messages = ref([
  {
    role: 'bot',
    text: '你好，这里是 AI 照相馆模拟客服与订单助手。可点选下方常见问题，或直接提交工单反馈。',
  },
]);
const history = ref([]);
const orders = ref([]);

const faqs = [
  {
    q: '支付未扣款正常吗？',
    a: '正常。当前支付采用模拟通道（channel=mock），仅写入真实订单与流水记录，不会真实扣款；支持在订单详情验证成功、失败或待确认状态。',
  },
  {
    q: '如何申请退款或重做？',
    a: '打开「我的订单」进入对应订单详情，已支付或已交付的订单可直接发起退款、重做或投诉工单，工作人员会在后台处理。',
  },
  {
    q: '照片上传提示未通过质检？',
    a: '创作工作台与人像精修已启用宽松单人质检，支持日常微笑与轻度侧脸；若仍被拒，请换用光线均匀、露出完整五官的清晰照片。',
  },
  {
    q: '证件照怎么排版打印？',
    a: '在「证件照」页面可使用多规格批量排版导出 ZIP，或在「我的作品」中选择标准证件照作品下载 6 寸打印排版图。',
  },
];

const isMobileTools = computed(() => route.path === '/tools' || route.path === '/photo-tools');

async function loadOrders() {
  if (!session.loggedIn) {
    orders.value = [];
    return;
  }
  loadingOrders.value = true;
  try {
    const list = await request('/orders');
    orders.value = (list || []).slice(0, 6);
  } catch {
    orders.value = [];
  } finally {
    loadingOrders.value = false;
  }
}

async function loadFeedbackHistory() {
  if (!session.loggedIn) {
    history.value = [];
    return;
  }
  try {
    history.value = (await request('/feedback')) || [];
  } catch {
    history.value = [];
  }
}

function scrollChatToBottom() {
  nextTick(() => {
    if (chatBox.value) chatBox.value.scrollTop = chatBox.value.scrollHeight;
  });
}

function askFaq(item) {
  messages.value = [
    ...messages.value,
    { role: 'user', text: item.q },
    { role: 'bot', text: item.a },
  ];
  scrollChatToBottom();
}

function askAboutOrder(ord) {
  category.value = 'order';
  orderNo.value = ord.order_no || '';
  tab.value = 'feedback';
}

async function submitFeedback() {
  if (sending.value) return;
  const text = content.value.trim();
  if (text.length < 2) {
    error.value = '请至少输入 2 个字的反馈内容。';
    return;
  }
  sending.value = true;
  error.value = '';
  try {
    const res = await request('/feedback', {
      method: 'POST',
      body: {
        category: category.value,
        order_no: orderNo.value.trim(),
        content: text,
        contact: contact.value.trim(),
      },
    });
    messages.value = [
      ...messages.value,
      { role: 'user', text: (res.order_no ? `[订单 ${res.order_no}] ` : '') + res.content },
      { role: 'bot', text: `工单 ${res.ticket_no} 已登记。${res.reply}` },
    ];
    scrollChatToBottom();
    content.value = '';
    if (session.loggedIn) {
      history.value = [res, ...history.value.filter(i => i.id !== res.id)].slice(0, 10);
    }
  } catch (e) {
    error.value = e.message || '提交反馈失败，请稍后重试。';
  } finally {
    sending.value = false;
  }
}

function handleExternalOpen(event) {
  open.value = true;
  if (event?.detail?.tab === 'orders' || event?.detail?.tab === 'feedback') {
    tab.value = event.detail.tab;
  }
}

watch(open, isOpen => {
  if (isOpen && session.loggedIn) {
    loadOrders();
    loadFeedbackHistory();
  }
});

watch(() => session.revision, () => {
  orders.value = [];
  history.value = [];
  if (open.value && session.loggedIn) {
    loadOrders();
    loadFeedbackHistory();
  }
});

onMounted(() => window.addEventListener('open-support-widget', handleExternalOpen));
onBeforeUnmount(() => window.removeEventListener('open-support-widget', handleExternalOpen));
</script>

<template>
  <div class="support-dock" :class="{ 'lift-mobile': isMobileTools }">
    <Transition name="dock-pop">
      <section v-if="open" class="support-panel" role="dialog" aria-label="订单与模拟客服反馈">
        <header class="support-head">
          <div class="support-title">
            <Headphones :size="17" class="accent-ic" />
            <strong>订单与模拟客服</strong>
          </div>
          <button type="button" class="close-btn" aria-label="关闭客服面板" @click="open = false">
            <X :size="16" />
          </button>
        </header>

        <div class="support-tabs" role="tablist">
          <button type="button" role="tab" :aria-selected="tab === 'feedback'" :class="{ active: tab === 'feedback' }" @click="tab = 'feedback'">
            <MessageSquare :size="14" />模拟客服反馈
          </button>
          <button type="button" role="tab" :aria-selected="tab === 'orders'" :class="{ active: tab === 'orders' }" @click="tab = 'orders'; loadOrders()">
            <CreditCard :size="14" />快捷订单
          </button>
        </div>

        <!-- Tab 1: Simulated customer service & real persisted feedback -->
        <div v-if="tab === 'feedback'" class="support-body">
          <div class="faq-list">
            <button v-for="item in faqs" :key="item.q" type="button" class="faq-chip" @click="askFaq(item)">
              {{ item.q }}
            </button>
          </div>

          <div ref="chatBox" class="chat-stream">
            <div v-for="(msg, idx) in messages" :key="idx" class="bubble" :class="msg.role">
              {{ msg.text }}
            </div>
          </div>

          <form class="fb-form" @submit.prevent="submitFeedback">
            <div class="fb-row">
              <select v-model="category" aria-label="反馈类型">
                <option value="order">订单与支付</option>
                <option value="after_sale">售后与重做</option>
                <option value="quality">拍照与质检</option>
                <option value="suggestion">功能建议</option>
              </select>
              <input v-model="orderNo" type="text" maxlength="40" placeholder="关联订单号（选填）" />
            </div>
            <textarea
              v-model="content"
              rows="2"
              maxlength="1000"
              placeholder="输入你的订单疑问或使用反馈，模拟客服将即时回复并保存记录…"
            />
            <p v-if="error" class="fb-err">{{ error }}</p>
            <div class="fb-actions">
              <span class="fb-note">模拟客服即时响应 · 反馈自动存档</span>
              <button type="submit" class="button primary fb-submit" :disabled="sending || content.trim().length < 2">
                <Send :size="14" />{{ sending ? '提交中…' : '发送反馈' }}
              </button>
            </div>
          </form>

          <div v-if="history.length" class="fb-history">
            <div class="history-label">最近反馈记录</div>
            <div v-for="item in history.slice(0, 3)" :key="item.id" class="history-item">
              <div class="history-top">
                <span>{{ item.ticket_no }} · {{ item.category_label }}</span>
                <CheckCircle2 :size="13" class="ok-ic" />
              </div>
              <p>{{ item.content }}</p>
            </div>
          </div>
        </div>

        <!-- Tab 2: Quick orders & mock payment shortcut -->
        <div v-else class="support-body">
          <p class="order-tip">当前使用模拟支付通道（channel=mock），可安全体验下单、优惠试算与交付下载，不会真实扣款。</p>
          <div v-if="!session.loggedIn" class="guest-box">
            <p>登录后可快速查看最近订单、发起模拟支付或联系售后。</p>
            <RouterLink to="/login" class="button primary compact-cta" @click="open = false">
              前往登录<ArrowRight :size="14" />
            </RouterLink>
          </div>
          <template v-else>
            <p v-if="loadingOrders" class="muted-line">正在读取最近订单…</p>
            <div v-else-if="!orders.length" class="guest-box">
              <p>暂无订单记录，可在「我的作品」中为喜欢的作品创建订单。</p>
              <RouterLink to="/works" class="button secondary compact-cta" @click="open = false">
                前往我的作品<ArrowRight :size="14" />
              </RouterLink>
            </div>
            <div v-else class="mini-orders">
              <div v-for="ord in orders" :key="ord.id" class="mini-order">
                <div class="mini-order-top">
                  <strong>{{ ord.item_name || 'AI 照相馆成片' }}</strong>
                  <span class="mini-status">{{ ord.status_label || statusNames[ord.status] || ord.status }}</span>
                </div>
                <div class="mini-order-meta">
                  <span>{{ ord.order_no }}</span>
                  <b>¥{{ money(ord.amount) }}</b>
                </div>
                <div class="mini-order-ops">
                  <RouterLink :to="'/orders/' + ord.id" class="mini-link" @click="open = false">
                    {{ ord.can_pay ? '去模拟支付' : '查看详情 / 下载' }}
                  </RouterLink>
                  <button type="button" class="mini-link subtle" @click="askAboutOrder(ord)">咨询客服</button>
                </div>
              </div>
            </div>
            <RouterLink to="/orders" class="all-orders-link" @click="open = false">
              查看全部订单与售后记录<ArrowRight :size="14" />
            </RouterLink>
          </template>
        </div>
      </section>
    </Transition>

    <button
      type="button"
      class="lens support-fab"
      :aria-expanded="open"
      aria-label="打开订单与模拟客服面板"
      @click="open = !open"
    >
      <Headphones :size="17" />
      <span>订单与客服</span>
    </button>
  </div>
</template>

<style scoped>
.support-dock {
  position: fixed;
  right: 22px;
  bottom: 22px;
  z-index: 48;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
}
.support-fab {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  padding: 10px 18px;
  font-size: 13px;
  font-weight: 600;
  color: #f4f8ff;
  background: linear-gradient(145deg, rgba(22, 36, 58, 0.9), rgba(10, 17, 29, 0.94));
  border: 1px solid rgba(200, 228, 255, 0.28);
  border-top-color: rgba(255, 255, 255, 0.34);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14), 0 12px 32px rgba(2, 6, 14, 0.56);
}
.support-fab:hover {
  border-color: var(--accent);
}

.support-panel {
  width: min(392px, calc(100vw - 28px));
  max-height: min(560px, calc(100dvh - 110px));
  display: flex;
  flex-direction: column;
  border-radius: 20px;
  border: 1px solid #d4e8ff36;
  background: linear-gradient(155deg, #162438f7, #0c1422fa);
  box-shadow: 0 20px 52px #02060ecc;
  backdrop-filter: blur(20px);
  overflow: hidden;
}
.support-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px 12px;
  border-bottom: 1px solid var(--line);
}
.support-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  color: #f4f8ff;
}
.accent-ic {
  color: var(--accent);
}
.close-btn {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  color: #cbd5e1;
  transition: background-color 160ms ease-out, color 160ms ease-out;
}
.close-btn:hover {
  background: #ffffff18;
  color: #ffffff;
}

.support-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  margin: 10px 14px 0;
  padding: 3px;
  border-radius: 11px;
  background: #0a121ec8;
  border: 1px solid var(--line);
}
.support-tabs button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 7px 8px;
  border-radius: 8px;
  font-size: 13px;
  color: #cbd5e1;
  transition: background-color 160ms ease-out, color 160ms ease-out;
}
.support-tabs button.active {
  background: var(--accent);
  color: #091a2c;
  font-weight: 600;
}

.support-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 12px 14px 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.faq-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.faq-chip {
  padding: 5px 10px;
  border-radius: 999px;
  border: 1px solid #c0e5ff38;
  background: #c0e5ff10;
  font-size: 12px;
  color: #dbeeff;
  transition: background-color 150ms ease-out, border-color 150ms ease-out;
}
.faq-chip:hover {
  background: #c0e5ff24;
  border-color: var(--accent);
}

.chat-stream {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 170px;
  overflow-y: auto;
  padding: 8px;
  border-radius: 12px;
  background: #09111db8;
  border: 1px solid #ffffff14;
}
.bubble {
  max-width: 92%;
  padding: 8px 11px;
  border-radius: 11px;
  font-size: 13px;
  line-height: 1.55;
}
.bubble.bot {
  align-self: flex-start;
  background: #17273be0;
  color: #e4eef9;
}
.bubble.user {
  align-self: flex-end;
  background: #c0e5ff28;
  border: 1px solid #c0e5ff4a;
  color: #f4f9ff;
}

.fb-form {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.fb-row {
  display: grid;
  grid-template-columns: 120px 1fr;
  gap: 8px;
}
.fb-form select,
.fb-form input,
.fb-form textarea {
  padding: 8px 10px;
  font-size: 13px;
  border-radius: 10px;
  min-height: 0;
}
.fb-form textarea {
  resize: none;
  min-height: 58px;
}
.fb-err {
  margin: 0;
  font-size: 12px;
  color: #ffb8aa;
}
.fb-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.fb-note {
  font-size: 12px;
  color: var(--muted);
}
.fb-submit {
  min-height: 36px;
  padding: 7px 14px;
  font-size: 13px;
  gap: 6px;
}

.fb-history {
  border-top: 1px solid var(--line);
  padding-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.history-label {
  font-size: 12px;
  color: var(--muted);
}
.history-item {
  padding: 7px 10px;
  border-radius: 10px;
  background: #ffffff08;
  border: 1px solid #ffffff16;
}
.history-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--accent);
}
.ok-ic {
  color: #8ce9b5;
}
.history-item p {
  margin: 4px 0 0;
  font-size: 12px;
  color: #dce6f2;
  line-height: 1.45;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.order-tip {
  margin: 0;
  padding: 9px 11px;
  border-radius: 10px;
  background: #c0e5ff12;
  border: 1px solid #c0e5ff30;
  font-size: 12px;
  line-height: 1.55;
  color: #d7e8fb;
}
.guest-box {
  padding: 16px 12px;
  text-align: center;
  border-radius: 12px;
  background: #ffffff06;
  border: 1px solid var(--line);
}
.guest-box p {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--muted);
}
.compact-cta {
  min-height: 36px;
  padding: 7px 14px;
  font-size: 13px;
}
.muted-line {
  margin: 8px 0;
  font-size: 13px;
  color: var(--muted);
}
.mini-orders {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.mini-order {
  padding: 10px 12px;
  border-radius: 12px;
  background: #ffffff08;
  border: 1px solid #ffffff1a;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.mini-order-top,
.mini-order-meta,
.mini-order-ops {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.mini-order-top strong {
  font-size: 13px;
  font-weight: 600;
  color: #f4f8ff;
}
.mini-status {
  font-size: 12px;
  color: var(--accent);
}
.mini-order-meta {
  font-size: 12px;
  color: var(--muted);
}
.mini-order-meta b {
  font-size: 13px;
  color: #f4f8ff;
}
.mini-link {
  font-size: 12px;
  color: var(--accent);
  padding: 2px 0;
}
.mini-link.subtle {
  color: #cbd5e1;
}
.all-orders-link {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-top: 4px;
  padding: 8px;
  border-radius: 10px;
  border: 1px solid var(--line);
  font-size: 13px;
  color: #e2effd;
  transition: background-color 160ms ease-out;
}
.all-orders-link:hover {
  background: #ffffff12;
}

.dock-pop-enter-active,
.dock-pop-leave-active {
  transform-origin: bottom right;
  transition: opacity 180ms ease-out, transform 220ms ease-out;
}
.dock-pop-enter-from,
.dock-pop-leave-to {
  opacity: 0;
  transform: translateY(10px) scale(0.96);
}

@media (max-width: 860px) {
  .support-dock {
    right: 14px;
    bottom: 16px;
  }
  .support-dock.lift-mobile {
    bottom: 108px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .dock-pop-enter-active,
  .dock-pop-leave-active {
    transition: none;
  }
}
</style>
