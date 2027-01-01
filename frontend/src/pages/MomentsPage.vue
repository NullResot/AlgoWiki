<template>
  <section class="moments-page">
    <nav class="moments-local-nav" aria-label="动态社区频道">
      <RouterLink :to="{ name: 'moments' }" class="active">社区动态</RouterLink>
      <RouterLink :to="{ name: 'pulse-discussions' }">每日讨论</RouterLink>
    </nav>
    <header class="moments-hero">
      <div>
        <h1>竞赛社群动态</h1>
        <p class="meta">记录学习日常，交流算法心得，分享每一次 AC 的喜悦。</p>
      </div>
      <div class="hero-status">
        <span :class="['status-pill', settings.is_enabled ? 'status-pill--ok' : '']">
          {{ settings.is_enabled ? "已开放" : "未开放" }}
        </span>
        <span :class="['status-pill', verification.status === 'verified' ? 'status-pill--ok' : '']">
          {{ verificationLabel }}
        </span>
        <button
          v-if="settings.is_enabled && settings.require_real_name && verification.status === 'verified' && verification.requires_reverification"
          type="button"
          class="btn btn-mini btn-accent"
          @click="openPhoneVerificationModal"
        >
          重新验证手机号
        </button>
      </div>
    </header>

    <section v-if="startError" class="notice-card" role="alert">
      <p>{{ startError }}</p>
      <button type="button" class="btn" @click="loadAll">重试</button>
    </section>
    <SkeletonBlock v-else-if="!ready" :lines="4" :line-height="36" label="正在读取社区设置" />
    <div v-else-if="!settings.is_enabled" class="notice-card">
      <h2>动态功能暂未开放</h2>
      <p v-if="auth.isManager" class="meta">可在管理台的动态社区管理中调整发布、评论和热门榜设置。</p>
      <p v-else class="meta">想和同学交流训练方法？每日讨论仍可参与。</p>
      <RouterLink :to="{ name: 'pulse-discussions' }" class="btn btn-accent">去每日讨论</RouterLink>
    </div>

    <template v-else>
      <section v-if="settings.require_real_name && verification.status !== 'verified'" class="notice-card compact">
        <div>
          <h2>完成手机号验证后使用动态</h2>
          <p class="meta">
            动态、评论、点赞和收藏仅面向已完成手机号验证的用户。点击“手机号验证”打开验证弹窗。
          </p>
        </div>
        <button type="button" class="btn btn-accent" @click="openPhoneVerificationModal">手机号验证</button>
      </section>

      <div class="moments-layout">
        <section class="feed-column" aria-label="动态信息流">
          <article v-if="canPublish && activeTab !== 'favorites'" class="publisher-card">
            <img
              v-if="auth.user?.avatar_url"
              class="avatar avatar-me avatar-image"
              :src="auth.user.avatar_url"
              alt=""
              width="44"
              height="44"
              decoding="async"
            />
            <div v-else class="avatar avatar-me">{{ initials(auth.user?.username || "ME") }}</div>
            <form class="publisher-body" @submit.prevent="publishMoment">
              <textarea
                v-model="publishForm.content"
                class="publisher-input"
                :maxlength="settings.max_text_length || 2000"
                rows="4"
                placeholder="写下你的算法心得，或分享竞赛日常（支持粘贴图片，Ctrl/⌘ + Enter 发送）..."
                @keydown.ctrl.enter.prevent="publishMoment"
                @keydown.meta.enter.prevent="publishMoment"
                @paste="handlePublisherPaste"
              ></textarea>
              <div v-if="imagePreviews.length" class="image-preview-grid">
                <div v-for="(item, index) in imagePreviews" :key="item.url" class="image-preview">
                  <img :src="item.url" alt="" />
                  <button type="button" @click="removeImage(index)">移除</button>
                </div>
              </div>
              <div class="publisher-toolbar">
                <label class="icon-action">
                  <input type="file" accept="image/jpeg,image/png,image/webp" multiple @change="onImagesSelected" />
                  <span>＋ 图片</span>
                </label>
                <span class="meta tabular-nums">{{ publishForm.content.length }}/{{ settings.max_text_length || 2000 }}</span>
                <button
                  v-if="publishForm.content || publishForm.images.length"
                  type="button"
                  class="btn btn-ghost"
                  @click="resetPublisher"
                >
                  清除
                </button>
                <button class="btn btn-accent" type="submit" :disabled="publishing || !publishForm.content.trim()">
                  {{ publishing ? "提交审核中..." : "发布动态" }}
                </button>
              </div>
            </form>
          </article>

          <article v-else-if="!canPublish && activeTab !== 'favorites'" class="notice-card compact">
            <strong>暂时不能发布</strong>
            <span class="meta">{{ publishBlockedReason }}</span>
          </article>

          <nav class="feed-tabs" aria-label="动态列表">
            <button
              v-for="item in tabs"
              :key="item.key"
              type="button"
              :class="{ active: activeTab === item.key }"
              :aria-pressed="activeTab === item.key"
              @click="switchTab(item.key)"
            >
              {{ item.label }}
            </button>
          </nav>

          <div class="feed-search">
            <input
              v-model.trim="momentSearch"
              class="input"
              aria-label="搜索动态"
              :placeholder="activeTab === 'favorites' ? '在收藏的动态中搜索' : '输入帖子 ID 或内容检索'"
              @keyup.enter="searchMoments"
            />
            <button class="btn btn-mini" type="button" @click="searchMoments">检索</button>
            <button v-if="momentSearch" class="btn btn-mini" type="button" @click="resetMomentSearch">清除</button>
          </div>

          <SkeletonBlock
            v-if="loading && !moments.length"
            :lines="5"
            :line-height="18"
            label="正在加载动态列表"
          />

          <article v-for="item in moments" :key="item.id" class="moment-card">
            <header class="moment-head">
              <img
                v-if="item.author?.avatar_url"
                class="avatar avatar-image"
                :src="item.author.avatar_url"
                alt=""
                width="44"
                height="44"
                loading="lazy"
                decoding="async"
              />
              <div v-else class="avatar">{{ initials(item.author?.username) }}</div>
              <div class="moment-author">
                <strong>{{ item.author?.username || "-" }}</strong>
                <span class="meta tabular-nums">#{{ item.id }} · {{ formatDateTime(item.published_at || item.created_at) }}</span>
              </div>
              <div class="menu-wrap">
                <button
                  type="button"
                  class="row-menu menu-trigger"
                  :aria-expanded="openMenuKey === `moment-${item.id}`"
                  aria-haspopup="menu"
                  aria-label="动态更多操作"
                  @click.stop="toggleActionMenu(`moment-${item.id}`)"
                >
                  ⋯
                </button>
                <Transition name="aw-popover">
                  <div
                    v-if="openMenuKey === `moment-${item.id}`"
                    class="menu-popover card"
                    role="menu"
                    @click.stop
                  >
                    <button type="button" role="menuitem" class="menu-popover-item" @click="handleMomentAction(item, 'report')">
                      举报动态
                    </button>
                    <button
                      v-if="item.can_manage && !item.is_featured"
                      type="button"
                      role="menuitem"
                      class="menu-popover-item"
                      @click="handleMomentAction(item, 'feature_on')"
                    >
                      设为精选
                    </button>
                    <button
                      v-if="item.can_manage && item.is_featured"
                      type="button"
                      role="menuitem"
                      class="menu-popover-item"
                      @click="handleMomentAction(item, 'feature_off')"
                    >
                      取消精选
                    </button>
                    <button
                      v-if="item.can_edit"
                      type="button"
                      role="menuitem"
                      class="menu-popover-item menu-popover-item--danger"
                      @click="handleMomentAction(item, 'delete')"
                    >
                      删除动态
                    </button>
                  </div>
                </Transition>
              </div>
            </header>

            <p class="moment-content">{{ item.content }}</p>

            <div v-if="item.images?.length" :class="momentImageGridClass(item.images.length)">
              <button
                v-for="(image, imageIndex) in item.images"
                :key="image.id"
                type="button"
                class="moment-image"
                @click="openImageViewer(item.images, imageIndex)"
              >
                <img :src="image.thumbnail_url || image.url" :alt="image.original_name || '动态图片'" loading="lazy" decoding="async" />
              </button>
            </div>

            <footer class="moment-actions">
              <button
                v-if="settings.reactions_enabled"
                type="button"
                class="tabular-nums"
                :class="{ active: item.liked }"
                :disabled="likeBusyIds.has(item.id)"
                @click="toggleLike(item)"
              >
                赞 {{ item.like_count || 0 }}
              </button>
              <button type="button" class="tabular-nums" @click="toggleComments(item)">
                评论 {{ item.comment_count || 0 }}
              </button>
              <button
                v-if="settings.favorites_enabled"
                type="button"
                :class="{ active: item.favorited }"
                :disabled="favoriteBusyIds.has(item.id)"
                @click="toggleFavorite(item)"
              >
                {{ item.favorited ? "已收藏" : "收藏" }}
              </button>
            </footer>

            <Transition name="aw-collapse">
              <section v-if="expandedComments.has(item.id)" class="comments-panel">
                <div v-if="commentsLoading[item.id]" class="meta">评论加载中...</div>
                <div v-for="comment in comments[item.id] || []" :key="comment.id" class="comment-row">
                  <img
                    v-if="comment.author?.avatar_url"
                    class="avatar avatar-small avatar-image"
                    :src="comment.author.avatar_url"
                    alt=""
                    width="28"
                    height="28"
                    loading="lazy"
                    decoding="async"
                  />
                  <div v-else class="avatar avatar-small">{{ initials(comment.author?.username) }}</div>
                  <div class="comment-bubble">
                    <strong>{{ comment.author?.username || "-" }}</strong>
                    <p>{{ comment.content }}</p>
                    <span class="meta tabular-nums">{{ formatDateTime(comment.created_at) }}</span>
                  </div>
                  <div class="menu-wrap">
                    <button
                      type="button"
                      class="comment-menu menu-trigger"
                      :aria-expanded="openMenuKey === `comment-${comment.id}`"
                      aria-haspopup="menu"
                      aria-label="评论更多操作"
                      @click.stop="toggleActionMenu(`comment-${comment.id}`)"
                    >
                      ⋯
                    </button>
                    <Transition name="aw-popover">
                      <div
                        v-if="openMenuKey === `comment-${comment.id}`"
                        class="menu-popover card"
                        role="menu"
                        @click.stop
                      >
                        <button type="button" role="menuitem" class="menu-popover-item" @click="handleCommentAction(item, comment, 'report')">
                          举报评论
                        </button>
                        <button
                          v-if="comment.can_delete || comment.can_manage"
                          type="button"
                          role="menuitem"
                          class="menu-popover-item menu-popover-item--danger"
                          @click="handleCommentAction(item, comment, 'delete')"
                        >
                          删除评论
                        </button>
                      </div>
                    </Transition>
                  </div>
                </div>
                <form v-if="canComment(item)" class="comment-form" @submit.prevent="postComment(item)">
                  <input
                    v-model.trim="commentDrafts[item.id]"
                    class="input"
                    :maxlength="settings.max_comment_length || 500"
                    placeholder="写一句善意的评论（Enter 发送）..."
                  />
                  <button class="btn btn-accent btn-mini" type="submit" :disabled="Boolean(postingCommentIds[item.id])">
                    {{ postingCommentIds[item.id] ? "发送中..." : "发送" }}
                  </button>
                </form>
                <p v-else class="meta">评论暂不可用。</p>
              </section>
            </Transition>
          </article>

          <div v-if="feedError" class="empty" role="alert">
            <p>{{ feedError }}</p>
            <button class="btn" type="button" @click="loadMoments()">重试</button>
          </div>
          <div v-else-if="!moments.length && !loading" class="empty">
            <p>{{ momentSearch ? "没有匹配的动态。" : activeTab === "favorites" ? "还没有收藏的动态。在帖子下点「收藏」就可以稍后再看。" : "还没有公开的动态。" }}</p>
            <button v-if="activeTab !== 'latest'" class="btn" type="button" @click="switchTab('latest')">浏览最新动态</button>
          </div>
          <button v-if="nextPage" class="btn load-more" type="button" :disabled="loading" @click="loadMoments(nextPage, true)">
            {{ loading ? "加载中..." : "加载更多" }}
          </button>
        </section>

        <aside class="side-column">
          <section class="side-card">
            <h3>我的状态</h3>
            <p><strong>{{ auth.user?.username || "-" }}</strong></p>
            <p class="meta">{{ verificationLabel }}</p>
          </section>

          <section class="side-card">
            <h3>热门前十</h3>
            <div v-if="hotMoments.length" class="hot-list">
              <button v-for="(item, index) in hotMoments" :key="item.id" type="button" @click="focusMoment(item)">
                <span>{{ index + 1 }}</span>
                <strong>{{ item.content }}</strong>
              </button>
            </div>
            <p v-else class="meta">热门榜暂未开放或暂无内容。</p>
          </section>

          <section class="side-card side-card--rules">
            <h3>动态规范提示</h3>
            <p>{{ settings.rules_summary }}</p>
          </section>
        </aside>
      </div>
    </template>

    <teleport to="body">
      <Transition name="aw-modal">
        <div v-if="phoneVerificationModalOpen" class="modal-backdrop" @click.self="closePhoneVerificationModal">
          <section class="verification-modal aw-modal-panel" role="dialog" aria-modal="true" aria-label="手机号验证">
            <header class="verification-modal__head">
              <div>
                <p class="kicker">手机号验证</p>
                <h2>完成验证后使用动态功能</h2>
              </div>
              <button type="button" class="icon-close" aria-label="关闭弹窗" @click="closePhoneVerificationModal">×</button>
            </header>
            <p class="meta">
              只有完成手机号验证后，才能发布、评论、点赞和收藏动态。站内只保存脱敏手机号与验证状态。
            </p>
            <form class="verification-form" @submit.prevent="checkPhoneVerificationCode">
              <input v-model.trim="verifyForm.phone_number" class="input" placeholder="手机号" autocomplete="tel" />
              <div class="verification-actions">
                <button class="btn" type="button" :disabled="submittingVerify || phoneVerificationSession.send_pending || phoneVerificationSession.check_pending" @click="sendPhoneVerificationCode">
                  {{ submittingVerify ? "发送中..." : "发送验证码" }}
                </button>
                <button
                  v-if="phoneVerificationSession.ticket_token"
                  class="btn btn-accent"
                  type="submit"
                  :disabled="checkingVerify || phoneVerificationSession.send_pending || phoneVerificationSession.check_pending"
                >
                  {{ checkingVerify ? "验证中..." : "完成验证" }}
                </button>
              </div>
              <input
                v-if="phoneVerificationSession.ticket_token"
                v-model.trim="verifyForm.verify_code"
                class="input"
                placeholder="短信验证码"
                inputmode="numeric"
                autocomplete="one-time-code"
              />
            </form>
            <p v-if="phoneVerificationSession.masked_phone" class="meta">
              验证码已发送至：{{ phoneVerificationSession.masked_phone }}，5 分钟内有效。
            </p>
            <p v-if="verification.review_note" class="meta">验证状态：{{ verification.review_note }}</p>
          </section>
        </div>
      </Transition>
    </teleport>

    <teleport to="body">
      <Transition name="aw-modal">
        <div v-if="imageViewer.open" class="image-viewer-backdrop" @click.self="closeImageViewer">
          <section class="image-viewer aw-modal-panel" role="dialog" aria-modal="true" aria-label="图片预览">
            <button type="button" class="image-viewer__close" aria-label="关闭预览" @click="closeImageViewer">×</button>
            <button
              v-if="imageViewer.images.length > 1"
              type="button"
              class="image-viewer__nav image-viewer__nav--prev"
              aria-label="上一张"
              @click.stop="showPreviousImage"
            >
              ‹
            </button>
            <img
              v-if="currentViewerImage"
              class="image-viewer__image"
              :src="currentViewerImage.url"
              :alt="currentViewerImage.original_name || '动态图片'"
              decoding="async"
            />
            <button
              v-if="imageViewer.images.length > 1"
              type="button"
              class="image-viewer__nav image-viewer__nav--next"
              aria-label="下一张"
              @click.stop="showNextImage"
            >
              ›
            </button>
            <p v-if="imageViewer.images.length > 1" class="image-viewer__count tabular-nums">
              {{ imageViewer.index + 1 }} / {{ imageViewer.images.length }}
            </p>
          </section>
        </div>
      </Transition>
    </teleport>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useRequestControllers } from "../composables/useRequestControllers";

import SkeletonBlock from "../components/SkeletonBlock.vue";
import { getCaptchaProof, captchaErrorMessage } from "../composables/useCaptcha";
import { useOverlayA11y } from "../composables/useOverlayA11y";
import api, { isRequestCanceled } from "../services/api";
import {
  beginPhoneVerificationCheck,
  beginPhoneVerificationSend,
  clearPhoneVerificationDraft,
  finishPhoneVerificationCheck,
  finishPhoneVerificationSend,
  getPhoneVerificationDraft,
  isPhoneVerificationGenerationCurrent,
  savePhoneVerificationDraft,
} from "../services/phoneVerificationDraft";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { safeScrollTo } from "../utils/motion";

const auth = useAuthStore();
const ui = useUiStore();
const route = useRoute();
const router = useRouter();
const requests = useRequestControllers();
const ready = ref(false);
const startError = ref("");
const feedError = ref("");

const settings = reactive({
  is_enabled: false,
  publishing_enabled: false,
  commenting_enabled: false,
  reactions_enabled: true,
  favorites_enabled: true,
  hot_list_enabled: false,
  featured_feed_enabled: false,
  require_real_name: true,
  max_text_length: 2000,
  max_comment_length: 500,
  max_images_per_post: 9,
  max_image_size_mb: 5,
  rules_summary: "",
});

const verification = reactive({
  status: "unverified",
  review_note: "",
  phone_masked: "",
  has_full_phone: false,
  requires_reverification: false,
});

const pendingPhoneVerification = getPhoneVerificationDraft();
const verifyForm = pendingPhoneVerification;
const phoneVerificationSession = pendingPhoneVerification;
const publishForm = reactive({ content: "", images: [] });
const imagePreviews = ref([]);
const moments = ref([]);
const hotMoments = ref([]);
const comments = reactive({});
const commentsLoading = reactive({});
const commentDrafts = reactive({});
const expandedComments = ref(new Set());
const activeTab = ref("latest");
const momentSearch = ref("");
const loading = ref(false);
const publishing = ref(false);
const submittingVerify = ref(false);
const checkingVerify = ref(false);
const phoneVerificationModalOpen = ref(false);
const imageViewer = reactive({ open: false, images: [], index: 0 });
const openMenuKey = ref("");
const likeBusyIds = reactive(new Set());
const favoriteBusyIds = reactive(new Set());
const postingCommentIds = reactive({});
const nextPage = ref(null);
let objectUrls = [];
const allowedImageMimeTypes = new Set(["image/jpeg", "image/png", "image/webp"]);

const tabs = computed(() =>
  [
    { key: "latest", label: "最新动态", enabled: true },
    { key: "featured", label: "站内精选", enabled: settings.featured_feed_enabled },
    { key: "hot", label: "热门前十", enabled: settings.hot_list_enabled },
    { key: "favorites", label: "我的收藏", enabled: settings.favorites_enabled },
  ].filter((item) => item.enabled)
);

const verificationLabel = computed(() => {
  const map = {
    verified: "已验证手机号",
    pending: "手机号验证中",
    rejected: "手机号验证未通过",
    revoked: "手机号验证已撤销",
    unverified: "未验证手机号",
  };
  return map[verification.status] || "未验证手机号";
});

const currentViewerImage = computed(() => imageViewer.images[imageViewer.index] || null);

const canPublish = computed(
  () =>
    settings.is_enabled &&
    settings.publishing_enabled &&
    (!settings.require_real_name || verification.status === "verified")
);

const publishBlockedReason = computed(() => {
  if (!settings.publishing_enabled) return "动态发布当前已由管理员关闭。";
  if (settings.require_real_name && verification.status !== "verified") {
    return "完成手机号验证后可以发布动态。";
  }
  return "当前不可发布动态。";
});

function getErrorText(error, fallback = "操作失败") {
  if (isRequestCanceled(error)) return "";
  const payload = error?.response?.data;
  if (!payload) return error?.message || fallback;
  if (typeof payload === "string") return payload;
  if (typeof payload.detail === "string") return payload.detail;
  const firstValue = Object.values(payload)[0];
  if (Array.isArray(firstValue)) return firstValue.join("；");
  return fallback;
}

function initials(value) {
  const text = String(value || "U").trim();
  return text.slice(0, 2).toUpperCase();
}

function formatDateTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}

function extractRows(data) {
  return Array.isArray(data?.results) ? data.results : Array.isArray(data) ? data : [];
}

function nextPageFromUrl(value) {
  if (!value) return null;
  try {
    const parsed = new URL(value, window.location.origin);
    const page = Number(parsed.searchParams.get("page"));
    return Number.isFinite(page) && page > 0 ? page : null;
  } catch {
    return null;
  }
}

async function loadSettings() {
  const { data } = await api.get("/moment-settings/current/");
  Object.assign(settings, data || {});
}

async function loadVerification() {
  const { data } = await api.get("/phone-verifications/me/");
  Object.assign(verification, data || {});
}

async function loadMoments(page = 1, append = false) {
  const controller = requests.replace("feed");
  loading.value = true;
  feedError.value = "";
  try {
    const params = { page };
    if (momentSearch.value) params.search = momentSearch.value;
    if (activeTab.value !== "latest") params.feed = activeTab.value;
    const { data } = await api.get("/moments/", { params, signal: controller.signal });
    if (!requests.isCurrent("feed", controller)) return;
    const rows = extractRows(data);
    moments.value = append ? [...moments.value, ...rows] : rows;
    nextPage.value = nextPageFromUrl(data?.next);
  } catch (error) {
    if (!requests.isCurrent("feed", controller) || isRequestCanceled(error)) return;
    feedError.value = getErrorText(error, "动态加载失败");
    if (!append) moments.value = [];
  } finally {
    if (requests.release("feed", controller)) loading.value = false;
  }
}

async function searchMoments() {
  if (activeTab.value === "hot" || activeTab.value === "featured") {
    await router.replace({ name: "moments" });
    return;
  }
  nextPage.value = null;
  await loadMoments();
}

async function resetMomentSearch() {
  momentSearch.value = "";
  nextPage.value = null;
  await loadMoments();
}

async function loadHotMoments() {
  if (!settings.hot_list_enabled) {
    hotMoments.value = [];
    return;
  }
  try {
    const { data } = await api.get("/moments/", { params: { feed: "hot" } });
    hotMoments.value = extractRows(data).slice(0, 10);
  } catch {
    hotMoments.value = [];
  }
}

async function loadLinkedMoment() {
  const momentId = Number(route.query.moment || 0);
  if (!Number.isFinite(momentId) || momentId <= 0) return;
  try {
    const { data } = await api.get("/moments/", { params: { id: momentId } });
    const [linkedMoment] = extractRows(data);
    if (linkedMoment?.id && linkedMoment.status === "published") {
      moments.value = [linkedMoment, ...moments.value.filter((item) => item.id !== linkedMoment.id)];
    }
  } catch {
    // The target may be hidden, deleted, pending review, or unavailable after shutdown.
  }
}

function momentImageGridClass(count) {
  const total = Number(count || 0);
  if (total <= 1) return ["moment-images", "moment-images--1"];
  if (total === 2) return ["moment-images", "moment-images--2"];
  if (total === 4) return ["moment-images", "moment-images--4"];
  if (total === 6) return ["moment-images", "moment-images--6"];
  if (total >= 9) return ["moment-images", "moment-images--9"];
  return ["moment-images", "moment-images--3"];
}

function openImageViewer(images, index = 0) {
  const rows = Array.isArray(images) ? images.filter((image) => image?.url) : [];
  if (!rows.length) return;
  imageViewer.images = rows;
  imageViewer.index = Math.min(Math.max(Number(index) || 0, 0), rows.length - 1);
  imageViewer.open = true;
}

function closeImageViewer() {
  imageViewer.open = false;
  imageViewer.images = [];
  imageViewer.index = 0;
}

function showPreviousImage() {
  if (!imageViewer.images.length) return;
  imageViewer.index = (imageViewer.index - 1 + imageViewer.images.length) % imageViewer.images.length;
}

function showNextImage() {
  if (!imageViewer.images.length) return;
  imageViewer.index = (imageViewer.index + 1) % imageViewer.images.length;
}

async function syncFeed() {
  const requested = route.query.feed;
  activeTab.value = tabs.value.some((item) => item.key === requested) ? requested : "latest";
  nextPage.value = null;
  moments.value = [];
  await loadMoments();
  if (activeTab.value === "latest") await loadLinkedMoment();
}

watch(() => [route.query.feed, route.query.moment], () => {
  if (ready.value && settings.is_enabled && route.name === "moments") syncFeed();
});

async function loadAll() {
  startError.value = "";
  try {
    await Promise.all([loadSettings(), loadVerification()]);
    ready.value = true;
    if (settings.is_enabled) await Promise.all([syncFeed(), loadHotMoments()]);
    if (verification.status === "verified") {
      clearPhoneVerificationSession();
      closePhoneVerificationModal();
    }
  } catch (err) {
    startError.value = getErrorText(err, "暂时无法进入社区。");
  }
}

function clearPhoneVerificationSession() {
  clearPhoneVerificationDraft();
}

function openPhoneVerificationModal() {
  phoneVerificationModalOpen.value = true;
}

function closePhoneVerificationModal() {
  phoneVerificationModalOpen.value = false;
}

useOverlayA11y(() => Boolean(phoneVerificationModalOpen.value), closePhoneVerificationModal);
useOverlayA11y(() => Boolean(imageViewer.open), closeImageViewer);

async function sendPhoneVerificationCode() {
  if (phoneVerificationSession.send_pending || phoneVerificationSession.check_pending) return;
  if (!verifyForm.phone_number) {
    ui.info("请输入手机号");
    return;
  }
  const phoneNumber = verifyForm.phone_number;
  const requestGeneration = beginPhoneVerificationSend();
  if (requestGeneration === null) return;
  submittingVerify.value = true;
  try {
    const captcha = await getCaptchaProof("send_sms_code");
    const { data } = await api.post("/phone-verifications/me/", {
      phone_number: phoneNumber,
      country_code: "86",
      captcha,
    });
    if (!savePhoneVerificationDraft(phoneNumber, data || {}, requestGeneration)) return;
    Object.assign(verification, data?.verification || data || {});
    ui.success("短信验证码已发送");
  } catch (error) {
    ui.error(getErrorText(error, "短信验证码发送失败"));
  } finally {
    finishPhoneVerificationSend(requestGeneration);
    submittingVerify.value = false;
  }
}

async function checkPhoneVerificationCode(options = {}) {
  const { quiet = false } = options;
  if (phoneVerificationSession.send_pending || phoneVerificationSession.check_pending) return;
  getPhoneVerificationDraft();
  if (!phoneVerificationSession.ticket_token) {
    if (!quiet) ui.info("请先发送验证码");
    return;
  }
  if (!verifyForm.verify_code) {
    if (!quiet) ui.info("请输入短信验证码");
    return;
  }
  const requestGeneration = beginPhoneVerificationCheck();
  if (requestGeneration === null) return;
  checkingVerify.value = true;
  try {
    const { data } = await api.post("/phone-verifications/check/", {
      ticket_token: phoneVerificationSession.ticket_token,
      phone_number: verifyForm.phone_number,
      verify_code: verifyForm.verify_code,
    });
    if (!isPhoneVerificationGenerationCurrent(requestGeneration)) return;
    Object.assign(verification, data || {});
    if (data?.status === "verified") {
      clearPhoneVerificationSession();
      verifyForm.phone_number = "";
      verifyForm.verify_code = "";
      if (!quiet) ui.success("手机号验证已通过");
      closePhoneVerificationModal();
    } else if (data?.status === "rejected") {
      clearPhoneVerificationSession();
      if (!quiet) ui.error("手机号验证未通过，请核对后重新发送验证码。");
    } else if (!quiet) {
      ui.info("手机号验证暂未完成，请输入正确验证码。");
    }
  } catch (error) {
    if (!quiet) ui.error(getErrorText(error, "手机号验证失败"));
  } finally {
    finishPhoneVerificationCheck(requestGeneration);
    checkingVerify.value = false;
  }
}

function revokeObjectUrls() {
  objectUrls.forEach((url) => URL.revokeObjectURL(url));
  objectUrls = [];
}

function acceptImageFiles(files = []) {
  if (!files.length) return;
  const maxCount = Number(settings.max_images_per_post || 9);
  const nextFiles = [...publishForm.images, ...files].slice(0, maxCount);
  const maxBytes = Number(settings.max_image_size_mb || 5) * 1024 * 1024;
  const accepted = [];
  for (const file of nextFiles) {
    const fileName = String(file?.name || "").toLowerCase();
    const hasAllowedExtension = [".jpg", ".jpeg", ".png", ".webp"].some((ext) => fileName.endsWith(ext));
    if (!allowedImageMimeTypes.has(file.type) && !hasAllowedExtension) {
      ui.info("仅支持 JPG、PNG、WebP 图片");
      continue;
    }
    if (file.size > maxBytes) {
      ui.info(`单张图片不能超过 ${settings.max_image_size_mb || 5}MB`);
      continue;
    }
    accepted.push(file);
  }
  publishForm.images = accepted;
  revokeObjectUrls();
  imagePreviews.value = accepted.map((file) => {
    const url = URL.createObjectURL(file);
    objectUrls.push(url);
    return { url, name: file.name };
  });
}

function onImagesSelected(event) {
  const files = Array.from(event.target.files || []);
  acceptImageFiles(files);
  event.target.value = "";
}

function handlePublisherPaste(event) {
  const clipboardItems = Array.from(event.clipboardData?.items || []);
  const imageFiles = clipboardItems
    .filter((entry) => entry.kind === "file" && entry.type?.startsWith("image/"))
    .map((entry) => entry.getAsFile())
    .filter(Boolean);
  if (!imageFiles.length) return;
  event.preventDefault();
  acceptImageFiles(imageFiles);
}

function removeImage(index) {
  publishForm.images.splice(index, 1);
  revokeObjectUrls();
  imagePreviews.value = publishForm.images.map((file) => {
    const url = URL.createObjectURL(file);
    objectUrls.push(url);
    return { url, name: file.name };
  });
}

function resetPublisher() {
  publishForm.content = "";
  publishForm.images = [];
  revokeObjectUrls();
  imagePreviews.value = [];
}

async function publishMoment() {
  if (!publishForm.content.trim()) {
    ui.info("请输入动态内容");
    return;
  }
  publishing.value = true;
  try {
    const form = new FormData();
    form.append("content", publishForm.content.trim());
    if (publishForm.images.length > 0) {
      const captcha = await getCaptchaProof("upload_image");
      form.append("captcha", JSON.stringify(captcha));
    }
    publishForm.images.forEach((file) => form.append("images", file));
    const { data } = await api.post("/moments/", form, { headers: { "Content-Type": "multipart/form-data" } });
    if (data?.status === "published" || data?.status === "pending") {
      resetPublisher();
    }
    const statusMessage = {
      published: "动态已发布",
      pending: "动态已提交审核",
      rejected: data?.review_note ? `动态未通过审核：${data.review_note}` : "动态未通过审核",
    }[data?.status] || "动态已提交审核";
    if (data?.status === "rejected") {
      ui.error(statusMessage);
    } else {
      ui.success(statusMessage);
    }
    await Promise.all([loadMoments(), loadHotMoments()]);
  } catch (error) {
    ui.error(captchaErrorMessage(error, getErrorText(error, "动态发布失败")));
  } finally {
    publishing.value = false;
  }
}

async function toggleLike(item) {
  if (!item?.id || likeBusyIds.has(item.id)) return;
  likeBusyIds.add(item.id);
  const prevLiked = Boolean(item.liked);
  const prevCount = Number(item.like_count || 0);
  item.liked = !prevLiked;
  item.like_count = Math.max(0, prevCount + (item.liked ? 1 : -1));
  try {
    const { data } = await api.post(`/moments/${item.id}/like/`);
    Object.assign(item, data.moment || {});
  } catch (error) {
    item.liked = prevLiked;
    item.like_count = prevCount;
    ui.error(getErrorText(error, "点赞失败"));
  } finally {
    likeBusyIds.delete(item.id);
  }
}

async function toggleFavorite(item) {
  if (!item?.id || favoriteBusyIds.has(item.id)) return;
  favoriteBusyIds.add(item.id);
  const prevFavorited = Boolean(item.favorited);
  item.favorited = !prevFavorited;
  try {
    const { data } = await api.post("/moments/" + item.id + "/favorite/");
    Object.assign(item, data.moment || {});
    if (activeTab.value === "favorites" && !data.favorited) await loadMoments();
    if (data.favorited) ui.success("已加入动态列表的「我的收藏」");
  } catch (error) {
    item.favorited = prevFavorited;
    ui.error(getErrorText(error, "收藏失败"));
  } finally {
    favoriteBusyIds.delete(item.id);
  }
}

async function loadComments(item) {
  commentsLoading[item.id] = true;
  try {
    const { data } = await api.get("/moment-comments/", { params: { moment: item.id } });
    comments[item.id] = extractRows(data);
  } catch (error) {
    ui.error(getErrorText(error, "评论加载失败"));
  } finally {
    commentsLoading[item.id] = false;
  }
}

async function toggleComments(item) {
  const next = new Set(expandedComments.value);
  if (next.has(item.id)) {
    next.delete(item.id);
    expandedComments.value = next;
    return;
  }
  next.add(item.id);
  expandedComments.value = next;
  await loadComments(item);
}

function canComment(item) {
  return settings.commenting_enabled && !item.comments_locked && (!settings.require_real_name || verification.status === "verified");
}

async function postComment(item) {
  if (!item?.id || postingCommentIds[item.id]) return;
  const content = String(commentDrafts[item.id] || "").trim();
  if (!content) {
    ui.info("请输入评论内容");
    return;
  }
  postingCommentIds[item.id] = true;
  try {
    const { data } = await api.post("/moment-comments/", { moment: item.id, content });
    commentDrafts[item.id] = "";
    ui.success(data?.status === "visible" ? "评论已发布" : "评论已提交审核");
    await loadComments(item);
    if (data?.status === "visible") {
      item.comment_count = Math.max(Number(item.comment_count || 0) + 1, (comments[item.id] || []).length);
    }
  } catch (error) {
    ui.error(getErrorText(error, "评论失败"));
  } finally {
    postingCommentIds[item.id] = false;
  }
}

function toggleActionMenu(key) {
  openMenuKey.value = openMenuKey.value === key ? "" : key;
}

function closeActionMenus() {
  if (openMenuKey.value) {
    openMenuKey.value = "";
  }
}

async function reportTarget({ targetType, id }) {
  const result = await ui.promptChoice({
    title: targetType === "moment" ? "举报动态" : "举报评论",
    message: "请选择举报原因，如有需要可填写补充说明：",
    confirmText: "提交举报",
    cancelText: "取消",
    tone: "danger",
    defaultChoice: "irrelevant",
    choices: [
      { value: "spam", label: "垃圾广告" },
      { value: "irrelevant", label: "内容无关" },
      { value: "abuse", label: "辱骂攻击" },
      { value: "cheating", label: "作弊违规" },
      { value: "privacy", label: "泄露隐私" },
      { value: "porn", label: "色情低俗" },
      { value: "political", label: "涉政敏感" },
      { value: "violence", label: "暴力恐怖" },
      { value: "other", label: "其他" },
    ],
    inputLabel: "补充说明（可选）",
    inputPlaceholder: "可填写具体违规情况，方便管理员快速核查",
  });
  if (!result) return;
  const reason = normalizeReportReason(result.choice);
  if (!reason) return;
  const description = result.text || "";
  try {
    if (targetType === "moment") {
      await api.post(`/moments/${id}/report/`, { reason, description });
    } else {
      await api.post(`/moment-comments/${id}/report/`, { reason, description });
    }
    ui.success("举报已提交");
  } catch (error) {
    ui.error(getErrorText(error, "举报失败"));
  }
}

function normalizeReportReason(value) {
  const raw = String(value || "").trim().toLowerCase();
  if (!raw) return "";
  const map = {
    垃圾信息: "spam",
    垃圾: "spam",
    spam: "spam",
    色情: "porn",
    porn: "porn",
    涉政: "political",
    政治: "political",
    political: "political",
    暴力: "violence",
    violence: "violence",
    辱骂: "abuse",
    攻击: "abuse",
    abuse: "abuse",
    隐私: "privacy",
    privacy: "privacy",
    作弊: "cheating",
    cheating: "cheating",
    无关: "irrelevant",
    irrelevant: "irrelevant",
    其他: "other",
    other: "other",
  };
  return map[raw] || "other";
}

async function handleMomentAction(item, action) {
  closeActionMenus();
  if (action === "report") {
    await reportTarget({ targetType: "moment", id: item.id });
  } else if (action === "delete") {
    const confirmed = await ui.confirm({
      title: "删除动态",
      message: "确认删除这条动态吗？其下评论也会同步删除。",
      confirmText: "确认删除",
      cancelText: "保留",
      tone: "danger",
    });
    if (!confirmed) return;
    try {
      await api.delete(`/moments/${item.id}/`);
      moments.value = moments.value.filter((row) => row.id !== item.id);
      ui.success("动态已删除");
    } catch (error) {
      ui.error(getErrorText(error, "删除失败"));
    }
  } else if (action === "feature_on" || action === "feature_off") {
    try {
      const { data } = await api.post(`/moments/${item.id}/set-hot/`, {
        is_featured: action === "feature_on",
      });
      Object.assign(item, data || {});
      ui.success(action === "feature_on" ? "已设为站内精选" : "已取消站内精选");
      if (activeTab.value === "featured" && action === "feature_off") {
        moments.value = moments.value.filter((row) => row.id !== item.id);
      }
      await loadHotMoments();
    } catch (error) {
      ui.error(getErrorText(error, "精选操作失败"));
    }
  }
}

async function handleCommentAction(momentItem, comment, action) {
  closeActionMenus();
  if (action === "report") {
    await reportTarget({ targetType: "comment", id: comment.id });
  } else if (action === "delete") {
    const confirmed = await ui.confirm({
      title: "删除评论",
      message: "确认删除这条动态评论吗？",
      confirmText: "确认删除",
      cancelText: "保留",
      tone: "danger",
    });
    if (!confirmed) return;
    try {
      await api.delete(`/moment-comments/${comment.id}/`);
      for (const key of Object.keys(comments)) {
        comments[key] = (comments[key] || []).filter((item) => item.id !== comment.id);
      }
      if (momentItem && Number(momentItem.comment_count || 0) > 0) {
        momentItem.comment_count = Math.max(0, Number(momentItem.comment_count) - 1);
      }
      ui.success("评论已删除");
    } catch (error) {
      ui.error(getErrorText(error, "删除失败"));
    }
  }
}

async function switchTab(key) {
  momentSearch.value = "";
  if (key === activeTab.value && !route.query.moment) return loadMoments();
  await router.replace({ name: "moments", query: key === "latest" ? {} : { feed: key } });
}

function focusMoment(item) {
  momentSearch.value = "";
  router.push({ name: "moments", query: { moment: item.id } });
  safeScrollTo({ top: 0, behavior: "smooth" });
}

function handleMomentsKeydown(event) {
  if (event.key === "Escape" && openMenuKey.value) {
    closeActionMenus();
    return;
  }
  if (!imageViewer.open) return;
  if (event.key === "ArrowLeft") {
    event.preventDefault();
    showPreviousImage();
  } else if (event.key === "ArrowRight") {
    event.preventDefault();
    showNextImage();
  }
}

onMounted(async () => {
  window.addEventListener("pointerdown", closeActionMenus);
  window.addEventListener("keydown", handleMomentsKeydown);
  await loadAll();
});

onBeforeUnmount(() => {
  window.removeEventListener("pointerdown", closeActionMenus);
  window.removeEventListener("keydown", handleMomentsKeydown);
  revokeObjectUrls();
});
</script>

<style scoped>
.moments-local-nav {
  display: flex;
  gap: 28px;
  align-items: center;
  min-height: 48px;
  margin-bottom: 24px;
  border-bottom: 1px solid var(--line);
}

.moments-local-nav a {
  position: relative;
  color: var(--muted);
  text-decoration: none;
  font-size: 14px;
}

.moments-local-nav a.active {
  color: var(--text);
}

.moments-local-nav a.active::after {
  content: "";
  position: absolute;
  right: 0;
  bottom: -16px;
  left: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--accent), #58bfc8);
}

.moments-page {
  display: grid;
  gap: 18px;
  max-width: 1180px;
  margin: 0 auto;
}

.moments-hero,
.notice-card,
.publisher-card,
.moment-card,
.side-card {
  border: 1px solid var(--hairline);
  background: var(--surface);
  box-shadow: var(--shadow-sm);
}

.moments-hero {
  display: flex;
  justify-content: space-between;
  gap: 18px;
  align-items: flex-start;
  border-radius: 22px;
  padding: 24px;
}

.kicker {
  margin: 0 0 6px;
  color: var(--accent);
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.moments-hero h1 {
  margin: 0;
  font-size: clamp(32px, 4vw, 48px);
}

.meta {
  margin: 0;
  color: var(--text-quiet);
  line-height: 1.65;
}

.hero-status {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.status-pill {
  border-radius: 999px;
  background: var(--surface-muted);
  color: var(--text-soft);
  font-size: 12px;
  font-weight: 800;
  padding: 6px 10px;
}

.status-pill--ok {
  background: color-mix(in srgb, var(--accent) 14%, var(--surface));
  color: var(--accent);
}

.notice-card {
  display: grid;
  gap: 12px;
  border-radius: 22px;
  padding: 18px;
}

.notice-card.compact {
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
}

.notice-card h2 {
  margin: 0;
}

.verify-form {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) auto;
  gap: 10px;
}

.verify-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: stretch;
}

.verify-actions .verify-form {
  flex: 1 1 520px;
}

.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal, 1200);
  display: grid;
  place-items: center;
  padding: 20px;
  background: color-mix(in srgb, #020617 48%, transparent);
  backdrop-filter: blur(8px);
}

.verification-modal {
  display: grid;
  gap: 14px;
  width: min(520px, 100%);
  border: 1px solid var(--hairline);
  border-radius: 22px;
  background: var(--surface);
  box-shadow: var(--shadow-lg);
  padding: 20px;
}

.verification-modal__head {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  align-items: flex-start;
}

.verification-modal h2 {
  margin: 0;
}

.icon-close {
  border: 0;
  border-radius: 999px;
  width: 32px;
  height: 32px;
  background: var(--surface-muted);
  color: var(--text-main);
  font-size: 20px;
  cursor: pointer;
}

.verification-form {
  display: grid;
  gap: 10px;
}

.verification-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.moments-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 320px;
  gap: 18px;
  align-items: start;
}

.feed-column,
.side-column {
  display: grid;
  gap: 16px;
}

.publisher-card {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 14px;
  border-radius: 28px;
  padding: 22px;
}

.avatar {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  display: inline-grid;
  place-items: center;
  flex: 0 0 auto;
  background: color-mix(in srgb, var(--accent) 16%, var(--surface-strong));
  color: var(--accent);
  font-weight: 900;
}

.avatar-me {
  background: var(--accent-gradient);
  color: var(--accent-contrast);
}

.avatar-small {
  width: 28px;
  height: 28px;
  font-size: 11px;
}

.avatar-image {
  display: block;
  object-fit: cover;
  padding: 0;
  background: var(--surface-strong);
  color: transparent;
}

.publisher-body {
  display: grid;
  gap: 12px;
}

.publisher-input {
  width: 100%;
  border: 0;
  outline: none;
  resize: vertical;
  min-height: 112px;
  background: transparent;
  color: var(--text);
  font: inherit;
}

.publisher-toolbar,
.moment-actions,
.moment-head,
.comment-form {
  display: flex;
  align-items: center;
  gap: 10px;
}

.publisher-toolbar {
  justify-content: flex-end;
  border-top: 1px solid var(--hairline);
  padding-top: 12px;
}

.icon-action {
  margin-right: auto;
  cursor: pointer;
  color: var(--accent);
  font-weight: 800;
}

.icon-action input {
  display: none;
}

.image-preview-grid,
.moment-images {
  display: grid;
  gap: 6px;
}

.image-preview-grid {
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
}

.moment-images {
  --moment-thumb-size: clamp(92px, 15vw, 132px);
  justify-content: start;
  width: fit-content;
  max-width: 100%;
}

.image-preview,
.moment-image {
  overflow: hidden;
  border: 1px solid var(--hairline);
  border-radius: 14px;
  background: var(--surface-strong);
}

.image-preview {
  position: relative;
  aspect-ratio: 4 / 3;
}

.image-preview img,
.moment-image img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.image-preview button {
  position: absolute;
  right: 6px;
  top: 6px;
  border: 0;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.58);
  color: #fff;
  padding: 4px 8px;
  font-size: 12px;
}

.feed-tabs {
  display: flex;
  gap: 8px;
}

.feed-search {
  display: flex;
  gap: 8px;
  align-items: center;
}

.feed-search .input {
  flex: 1 1 220px;
}

.feed-tabs button,
.moment-actions button {
  border: 1px solid var(--hairline);
  border-radius: 999px;
  background: var(--surface);
  color: var(--text-soft);
  padding: 8px 14px;
  font-weight: 800;
  cursor: pointer;
}

.feed-tabs button.active,
.moment-actions button.active {
  border-color: color-mix(in srgb, var(--accent) 36%, transparent);
  color: var(--accent);
  background: color-mix(in srgb, var(--accent) 10%, var(--surface));
}

.moment-card {
  display: grid;
  gap: 14px;
  border-radius: 24px;
  padding: 18px;
}

.moment-head {
  justify-content: space-between;
}

.moment-author {
  display: grid;
  min-width: 0;
  overflow-wrap: anywhere;
  gap: 2px;
  margin-right: auto;
}

.menu-wrap {
  position: relative;
  flex: 0 0 auto;
}

.row-menu,
.comment-menu {
  border: 1px solid var(--hairline);
  border-radius: 999px;
  background: var(--surface);
  color: var(--text-soft);
  padding: 6px 10px;
  cursor: pointer;
  line-height: 1;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.row-menu:hover,
.comment-menu:hover {
  border-color: color-mix(in srgb, var(--accent) 30%, var(--hairline));
  color: var(--text-strong);
}

.menu-popover {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  z-index: var(--z-popover, 36);
  min-width: 132px;
  padding: 6px;
  display: grid;
  gap: 4px;
  background: var(--surface-overlay, var(--surface));
  border: 1px solid var(--panel-border-strong, var(--hairline));
  border-radius: 14px;
  box-shadow: var(--shadow-md);
}

.menu-popover-item {
  border: 0;
  background: transparent;
  color: var(--text);
  border-radius: 10px;
  padding: 8px 10px;
  font-size: 13px;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
  transition: background-color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.menu-popover-item:hover {
  background: color-mix(in srgb, var(--accent) 10%, transparent);
}

.menu-popover-item--danger {
  color: color-mix(in srgb, var(--danger, #e11d48) 85%, var(--text-strong));
}

.menu-popover-item--danger:hover {
  background: color-mix(in srgb, var(--danger, #e11d48) 12%, transparent);
}

.moment-content {
  margin: 0;
  color: var(--text);
  font-size: 15px;
  line-height: 1.8;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.moment-image {
  padding: 0;
  cursor: zoom-in;
}

.moment-images--1 {
  display: block;
  width: 100%;
}

.moment-images--1 .moment-image {
  display: block;
  width: fit-content;
  max-width: min(360px, 72vw);
  max-height: 420px;
  aspect-ratio: auto;
}

.moment-images--1 .moment-image img {
  width: auto;
  height: auto;
  max-width: 100%;
  max-height: 420px;
  object-fit: contain;
}

.moment-images--2 {
  grid-template-columns: repeat(2, var(--moment-thumb-size));
}

.moment-images--3,
.moment-images--6,
.moment-images--9 {
  grid-template-columns: repeat(3, var(--moment-thumb-size));
}

.moment-images--4 {
  grid-template-columns: repeat(2, var(--moment-thumb-size));
}

.moment-images--2 .moment-image,
.moment-images--3 .moment-image,
.moment-images--4 .moment-image,
.moment-images--6 .moment-image,
.moment-images--9 .moment-image {
  width: var(--moment-thumb-size);
  aspect-ratio: 1;
}

.image-viewer-backdrop {
  position: fixed;
  inset: 0;
  z-index: var(--z-lightbox, 1300);
  display: grid;
  place-items: center;
  padding: 28px;
  background: rgba(10, 15, 28, 0.86);
}

.image-viewer {
  position: relative;
  display: grid;
  place-items: center;
  width: min(1080px, 100%);
  height: min(760px, 90vh);
}

.image-viewer__image {
  max-width: 100%;
  max-height: 100%;
  border-radius: 12px;
  object-fit: contain;
  box-shadow: 0 24px 80px rgba(0, 0, 0, 0.35);
}

.image-viewer__close,
.image-viewer__nav {
  position: absolute;
  border: 0;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  color: #0f172a;
  cursor: pointer;
  box-shadow: var(--shadow-sm);
}

.image-viewer__close {
  top: 0;
  right: 0;
  width: 38px;
  height: 38px;
  font-size: 24px;
}

.image-viewer__nav {
  top: 50%;
  width: 42px;
  height: 42px;
  transform: translateY(-50%);
  font-size: 28px;
}

.image-viewer__nav--prev {
  left: 0;
}

.image-viewer__nav--next {
  right: 0;
}

.image-viewer__count {
  position: absolute;
  bottom: 0;
  left: 50%;
  margin: 0;
  transform: translateX(-50%);
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.68);
  color: #fff;
  padding: 6px 12px;
  font-size: 13px;
  font-weight: 800;
}

.comments-panel {
  display: grid;
  gap: 10px;
  border-top: 1px solid var(--hairline);
  padding-top: 12px;
}

.comment-row {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 8px;
  align-items: start;
}

.comment-bubble {
  display: grid;
  gap: 4px;
  border: 1px solid var(--hairline);
  border-radius: 14px;
  background: var(--surface-strong);
  padding: 9px 11px;
}

.comment-bubble p {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.comment-form {
  align-items: stretch;
}

.comment-form .input {
  min-width: 0;
  flex: 1;
}

.comment-form button, .publisher-toolbar button, .feed-search button {
  white-space: nowrap;
  flex-shrink: 0;
}

.side-card {
  display: grid;
  gap: 10px;
  border-radius: 22px;
  padding: 16px;
}

.side-card h3 {
  margin: 0;
}

.side-card--rules p {
  margin: 0;
  color: var(--text-soft);
  line-height: 1.72;
}

.hot-list {
  display: grid;
  gap: 8px;
}

.hot-list button {
  border: 0;
  display: grid;
  grid-template-columns: 24px minmax(0, 1fr);
  gap: 8px;
  text-align: left;
  background: transparent;
  color: var(--text);
  padding: 6px 0;
  cursor: pointer;
}

.hot-list span {
  color: var(--accent);
  font-weight: 900;
}

.hot-list strong {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.empty,
.load-more {
  justify-self: center;
}

@media (max-width: 960px) {
  .notice-card.compact,
  .moments-layout,
  .verify-form {
    grid-template-columns: 1fr;
  }

  .moments-hero,
  .publisher-toolbar {
    align-items: flex-start;
    flex-direction: column;
  }

  .publisher-card {
    grid-template-columns: 1fr;
  }

  .moment-images {
    --moment-thumb-size: clamp(86px, 28vw, 112px);
  }

  .moment-images--1 .moment-image {
    max-width: min(320px, 78vw);
    max-height: 360px;
  }

  .moment-images--1 .moment-image img {
    max-height: 360px;
  }

  .image-viewer-backdrop {
    padding: 16px;
  }
}
.feed-search .input { min-width: 0; flex: 1; }
.feed-tabs, .feed-search { min-width: 0; }
.feed-tabs { flex-wrap: wrap; }
.empty { text-align: center; color: var(--text-soft); }
@media (max-width: 620px) {
  .feed-tabs { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
  .feed-tabs button { white-space: nowrap; min-height: 40px; }
}
</style>
