<template>
  <section class="manager-stack community-manager">
    <header class="section-head">
      <h2>社区运营</h2>
      <button class="btn btn-mini" type="button" :disabled="loading || dirtySettings || savingSettings" @click="loadAll">
        {{ loading ? "刷新中…" : "刷新" }}
      </button>
    </header>
    <p v-if="overviewError" class="warning" role="alert">统计和设置暂时不可用，请刷新后重试。</p>
    <p v-else-if="totals" class="meta">
      共 {{ totals.moments }} 条动态 · 已驳回图片 {{ totals.images_rejected }} 张 · 已验证手机号 {{ totals.phone_verified }} 个
    </p>
    <div role="group" aria-label="社区管理分区" class="sections">
      <button v-for="section in sections" :key="section.id" type="button"
        :aria-pressed="active === section.id" :disabled="savingSettings"
        @click="selectSection(section.id)">
        {{ section.title }}
        <strong v-if="section.pending && totals" :aria-label="'待处理 ' + totals[section.pending] + ' 条'">
          {{ totals[section.pending] }}
        </strong>
      </button>
    </div>
    <p class="meta">分区名称旁的数字表示待处理条数。</p>

    <section v-if="active === 'settings' && totals" class="settings-panel">
      <div class="panel-title">
        <h3>全局开关</h3>
        <span class="meta">调整动态发布、评论和热门榜。保存后生效。</span>
      </div>
      <div class="switch-grid">
        <label v-for="item in switchItems" :key="item.key" class="switch-line">
          <input v-model="settingsForm[item.key]" type="checkbox" />
          <span>{{ item.label }}</span>
        </label>
      </div>
      <div class="form-grid">
        <label>
          <span>每日发帖上限</span>
          <input v-model.number="settingsForm.daily_post_limit" class="input" type="number" min="1" />
        </label>
        <label>
          <span>每日评论上限</span>
          <input v-model.number="settingsForm.daily_comment_limit" class="input" type="number" min="1" />
        </label>
        <label>
          <span>每条最多图片</span>
          <input v-model.number="settingsForm.max_images_per_post" class="input" type="number" min="0" max="9" />
        </label>
        <label>
          <span>单图大小 MB</span>
          <input v-model.number="settingsForm.max_image_size_mb" class="input" type="number" min="1" max="20" />
        </label>
        <label>
          <span>热门窗口天数</span>
          <input v-model.number="settingsForm.hot_window_days" class="input" type="number" min="1" />
        </label>
        <label>
          <span>热门前十数量</span>
          <input v-model.number="settingsForm.hot_limit" class="input" type="number" min="1" max="10" />
        </label>
        <label>
          <span>新用户人工复核条数</span>
          <input v-model.number="settingsForm.new_user_manual_review_count" class="input" type="number" min="0" max="50" />
        </label>
        <label>
          <span>举报自动隐藏阈值</span>
          <input v-model.number="settingsForm.auto_hide_report_threshold" class="input" type="number" min="1" />
        </label>
      </div>
      <label class="rules-block">
        <span>规范说明</span>
        <textarea v-model.trim="settingsForm.rules_summary" class="textarea" rows="4"></textarea>
      </label>
      <button class="btn btn-accent" type="button" :disabled="savingSettings || !dirtySettings" @click="saveSettings">
        {{ savingSettings ? "保存中…" : "保存设置" }}
      </button>
    </section>

    <section v-if="active === 'moments'" class="card-block">
      <div class="panel-title">
        <h3>动态列表</h3>
        <div class="filter-row">
          <select aria-label="动态状态" v-model="filters.status" class="select compact" @change="loadList()">
            <option value="">全部状态</option>
            <option v-for="item in momentStatusOptions" :key="item.value" :value="item.value">{{ item.label }}</option>
          </select>
          <input aria-label="搜索动态编号、内容或用户" v-model.trim="filters.search" class="input compact" placeholder="内容或用户" @keyup.enter="loadList()" />
          <button class="btn btn-mini" type="button" @click="loadList()">筛选</button>
        </div>
      </div>
      <div v-if="!listError && !listBusy" class="table-shell">
        <div class="table-row table-head">
          <span>作者</span>
          <span>内容</span>
          <span>状态</span>
          <span>赞 / 藏 / 评 / 举</span>
          <span>操作</span>
        </div>
        <div v-for="item in moments" :key="item.id" class="table-row">
          <span><span class="mobile-label">作者</span>#{{ item.id }} · {{ item.author?.username || "-" }}</span>
          <span class="ellipsis" :title="item.content"><span class="mobile-label">内容</span>{{ item.content }}</span>
          <span><span class="mobile-label">状态</span>{{ labelMap.momentStatus[item.status] || item.status }}</span>
          <span class="tabular-nums"><span class="mobile-label">赞 / 藏 / 评 / 举</span>{{ item.like_count || 0 }} / {{ item.favorite_count || 0 }} / {{ item.comment_count || 0 }} / {{ item.report_count || 0 }}</span>
          <span class="action-inline">
            <select :aria-label="'动态 ' + item.id + ' 的处理方式'" v-model="momentActions[item.id]" class="select compact">
              <option value="">选择</option>
              <option value="approve">通过</option>
              <option value="reject">驳回</option>
              <option value="hide">隐藏</option>
              <option value="restore">恢复</option>
              <option value="hot_on">允许热门</option>
              <option value="hot_off">禁止热门</option>
              <option value="feature_on">设为精选</option>
              <option value="feature_off">取消精选</option>
              <option value="lock_comments">锁定评论</option>
              <option value="unlock_comments">解锁评论</option>
              <option value="delete">删除</option>
            </select>
            <button
              class="btn btn-mini"
              type="button"
              :disabled="!momentActions[item.id] || busyMomentId === item.id"
              @click="applyMomentAction(item)"
            >
              {{ busyMomentId === item.id ? "执行中..." : "执行" }}
            </button>
          </span>
        </div>
      </div>
      <p v-if="!listBusy && !listError && !moments.length" class="empty">暂无动态。</p>
    </section>

    <section v-if="active === 'comments'" class="card-block">
      <div class="panel-title">
        <h3>评论管理</h3>
        <div class="filter-row">
          <select aria-label="评论状态" v-model="filters.commentStatus" class="select compact" @change="loadList()">
            <option value="">全部状态</option>
            <option value="pending">待审</option>
            <option value="visible">可见</option>
            <option value="rejected">驳回</option>
            <option value="hidden">隐藏</option>
            <option value="deleted">删除</option>
          </select>
          <button class="btn btn-mini" type="button" @click="loadList()">刷新</button>
        </div>
      </div>
      <div v-if="!listError && !listBusy" class="table-shell">
        <div class="table-row table-head">
          <span>作者</span>
          <span>评论</span>
          <span>所属动态</span>
          <span>状态</span>
          <span>操作</span>
        </div>
        <div v-for="item in comments" :key="item.id" class="table-row">
          <span><span class="mobile-label">作者</span>{{ item.author?.username || "-" }}</span>
          <span class="ellipsis" :title="item.content"><span class="mobile-label">评论</span>{{ item.content }}</span>
          <span class="ellipsis"><span class="mobile-label">所属动态</span>{{ item.moment_summary || item.moment?.content || `#${item.moment}` }}</span>
          <span><span class="mobile-label">状态</span>{{ labelMap.commentStatus[item.status] || item.status }}</span>
          <span class="action-inline">
            <select :aria-label="'动态评论 ' + item.id + ' 的处理方式'" v-model="commentActions[item.id]" class="select compact">
              <option value="">选择</option>
              <option value="approve">通过</option>
              <option value="reject">驳回</option>
              <option value="hide">隐藏</option>
              <option value="restore">恢复</option>
              <option value="delete">删除</option>
            </select>
            <button
              class="btn btn-mini"
              type="button"
              :disabled="!commentActions[item.id] || busyCommentId === item.id"
              @click="applyCommentAction(item)"
            >
              {{ busyCommentId === item.id ? "执行中..." : "执行" }}
            </button>
          </span>
        </div>
      </div>
      <p v-if="!listBusy && !listError && !comments.length" class="empty">没有符合条件的记录。</p>
    </section>

    <section v-if="active === 'images'" class="card-block">
      <div class="panel-title">
        <div>
          <h3>图片审核</h3>
          <p class="meta">图片驳回会使对应动态离开公开列表；被驳回/隐藏的图片会进入到期清理队列。</p>
        </div>
        <div class="filter-row">
          <select aria-label="图片状态" v-model="filters.imageStatus" class="select compact" @change="loadList()">
            <option value="">全部状态</option>
            <option value="pending">待审</option>
            <option value="approved">通过</option>
            <option value="rejected">驳回</option>
            <option value="hidden">隐藏</option>
          </select>
          <input aria-label="搜索图片" v-model.trim="filters.imageSearch" class="input compact" placeholder="搜索图片 / 动态 ID / 用户" @keyup.enter="loadList()" />
          <button class="btn btn-mini" type="button" @click="loadList()">筛选</button>
        </div>
      </div>
      <div v-if="!listError && !listBusy" class="table-shell">
        <div class="table-row table-head image-table-row">
          <span>预览</span>
          <span>上传者</span>
          <span>所属动态</span>
          <span>状态</span>
          <span>审核信息</span>
          <span>操作</span>
        </div>
        <div v-for="item in momentImages" :key="item.id" class="table-row image-table-row">
          <span>
            <img v-if="item.thumbnail_url || item.url" class="image-thumb" :src="item.thumbnail_url || item.url" alt="" loading="lazy" decoding="async" />
            <span v-else class="image-thumb image-thumb--empty">-</span>
          </span>
          <span><span class="mobile-label">上传者</span>#{{ item.id }} · {{ item.uploaded_by?.username || "-" }}</span>
          <span class="ellipsis" :title="item.moment_content"><span class="mobile-label">所属动态</span>#{{ item.moment }} · {{ item.moment_content || "-" }}</span>
          <span><span class="mobile-label">状态</span>{{ labelMap.imageStatus[item.status] || item.status }}</span>
          <span class="ellipsis" :title="formatImageTrace(item)"><span class="mobile-label">审核信息</span>{{ formatImageTrace(item) }}</span>
          <span class="action-inline">
            <select :aria-label="'图片 ' + item.id + ' 的处理方式'" v-model="imageActions[item.id]" class="select compact">
              <option value="">选择</option>
              <option value="approve">通过</option>
              <option value="reject">驳回</option>
              <option value="hide">隐藏</option>
              <option value="restore">恢复待审</option>
              <option value="remoderate">重新机审</option>
            </select>
            <button
              class="btn btn-mini"
              type="button"
              :disabled="!imageActions[item.id] || busyImageId === item.id"
              @click="applyImageAction(item)"
            >
              {{ busyImageId === item.id ? "执行中..." : "执行" }}
            </button>
          </span>
        </div>
      </div>
      <p v-if="!listBusy && !listError && !momentImages.length" class="empty">暂无图片记录。</p>
    </section>

    <section v-if="active === 'reports'" class="card-block">
      <div class="panel-title">
        <h3>举报中心</h3>
        <div class="filter-row">
          <select aria-label="举报状态" v-model="filters.reportStatus" class="select compact" @change="loadList()">
            <option value="">全部状态</option>
            <option value="pending">待处理</option>
            <option value="resolved">已处理</option>
            <option value="rejected">已驳回</option>
          </select>
          <button class="btn btn-mini" type="button" @click="loadList()">刷新</button>
        </div>
      </div>
      <div v-if="!listError && !listBusy" class="table-shell">
        <div class="table-row table-head">
          <span>举报对象</span>
          <span>原因</span>
          <span>状态</span>
          <span>说明</span>
          <span>操作</span>
        </div>
        <div v-for="item in reports" :key="item.id" class="table-row">
          <span><span class="mobile-label">举报对象</span>{{ reportTargetLabel(item) }}</span>
          <span><span class="mobile-label">原因</span>{{ labelMap.reportReason[item.reason] || item.reason }}</span>
          <span><span class="mobile-label">状态</span>{{ labelMap.reportStatus[item.status] || item.status }}</span>
          <span class="ellipsis" :title="item.description"><span class="mobile-label">说明</span>{{ item.description || "-" }}</span>
          <span class="action-inline">
            <select :aria-label="'举报 ' + item.id + ' 的处理方式'" v-model="reportActions[item.id]" class="select compact">
              <option value="">选择</option>
              <option value="resolve">删除目标并处理</option>
              <option value="reject">驳回举报</option>
            </select>
            <button
              class="btn btn-mini"
              type="button"
              :disabled="!reportActions[item.id] || busyReportId === item.id"
              @click="applyReportAction(item)"
            >
              {{ busyReportId === item.id ? "执行中..." : "执行" }}
            </button>
          </span>
        </div>
      </div>
      <p v-if="!listBusy && !listError && !reports.length" class="empty">没有符合条件的记录。</p>
    </section>

    <section v-if="active === 'verification'" class="card-block">
      <div class="panel-title">
        <div>
          <h3>手机号验证</h3>
          <p class="meta">用户通过阿里云短信认证服务完成验证；管理员只处理异常拒绝、撤销和必要的超管手动通过。</p>
        </div>
        <div class="filter-row">
          <select aria-label="手机号验证状态" v-model="filters.phoneStatus" class="select compact" @change="loadList()">
            <option value="">全部状态</option>
            <option value="pending">认证中</option>
            <option value="verified">已验证</option>
            <option value="rejected">未通过</option>
            <option value="revoked">撤销</option>
          </select>
          <button class="btn btn-mini" type="button" @click="loadList()">刷新</button>
        </div>
      </div>
      <div v-if="!listError && !listBusy" class="table-shell">
        <div class="table-row table-head">
          <span>用户</span>
          <span>手机号</span>
          <span>状态</span>
          <span>第三方流水</span>
          <span>操作</span>
        </div>
        <div v-for="item in verifications" :key="item.id" class="table-row">
          <span><span class="mobile-label">用户</span>{{ item.user?.username || "-" }}</span>
          <span><span class="mobile-label">手机号</span>{{ item.phone_masked || "-" }} / {{ item.phone_last4 || "-" }}</span>
          <span><span class="mobile-label">状态</span>{{ labelMap.phoneStatus[item.status] || item.status }}</span>
          <span class="ellipsis" :title="formatVerificationTrace(item)"><span class="mobile-label">第三方流水</span>{{ formatVerificationTrace(item) }}</span>
          <span class="action-inline">
            <select :aria-label="'手机号验证 ' + item.id + ' 的处理方式'" v-model="verificationActions[item.id]" class="select compact">
              <option value="">选择</option>
              <option value="approve">手动通过</option>
              <option value="reject">异常拒绝</option>
              <option value="revoke">撤销</option>
            </select>
            <button
              class="btn btn-mini"
              type="button"
              :disabled="!verificationActions[item.id] || busyVerificationId === item.id"
              @click="applyVerificationAction(item)"
            >
              {{ busyVerificationId === item.id ? "执行中..." : "执行" }}
            </button>
          </span>
        </div>
      </div>
      <p v-if="!listBusy && !listError && !verifications.length" class="empty">没有符合条件的记录。</p>
    </section>

    <MomentRestrictionEditor v-if="active === 'permissions'" ref="permissions" />

    <section v-if="active === 'logs'" class="card-block">
      <div class="panel-title">
        <h3>审计日志</h3>
        <button class="btn btn-mini" type="button" @click="loadList()">刷新</button>
      </div>
      <div v-if="!listError && !listBusy" class="table-shell">
        <div class="table-row table-head">
          <span>时间</span>
          <span>事件</span>
          <span>对象</span>
          <span>操作人</span>
          <span>详情</span>
        </div>
        <div v-for="item in auditLogs" :key="item.id" class="table-row">
          <span><span class="mobile-label">时间</span>{{ formatDateTime(item.created_at) }}</span>
          <span><span class="mobile-label">事件</span>{{ labelMap.auditEvent[item.event_type] || item.event_type }}</span>
          <span><span class="mobile-label">对象</span>{{ item.target_type || "-" }}{{ item.target_id ? ` #${item.target_id}` : "" }}</span>
          <span><span class="mobile-label">操作人</span>{{ item.actor?.username || "-" }}</span>
          <span class="ellipsis" :title="JSON.stringify(item.payload || {})"><span class="mobile-label">详情</span>{{ JSON.stringify(item.payload || {}) }}</span>
        </div>
      </div>
      <p v-if="!listBusy && !listError && !auditLogs.length" class="empty">没有符合条件的记录。</p>
    </section>
    <p v-if="listBusy" role="status" class="meta">正在读取记录…</p>
    <p v-else-if="listError" class="warning" role="alert">
      {{ listError }}
      <button type="button" class="btn btn-mini" @click="loadList()">重试</button>
    </p>
    <nav v-if="!listError && !listBusy && (hasNext || page > 1)" class="pages" aria-label="社区管理分页">
      <button type="button" class="btn" :disabled="page <= 1" @click="turnPage(page - 1)">上一页</button>
      <span>第 {{ page }} 页</span>
      <button type="button" class="btn" :disabled="!hasNext" @click="turnPage(page + 1)">下一页</button>
    </nav>
  </section>
</template>

<script setup>
import { extractApiError as getErrorText } from "../../utils/format";
import { computed, nextTick, onMounted, reactive, ref } from "vue";
import { useRequestControllers } from "../../composables/useRequestControllers";
import { useUnsavedGuard } from "../../composables/useUnsavedGuard";
import { changedSettings } from "../../utils/moderationActivity";
import { goToReadingTarget } from "../../utils/motion";
import MomentRestrictionEditor from "./MomentRestrictionEditor.vue";

import api from "../../services/api";
import { useUiStore } from "../../stores/ui";

const ui = useUiStore();

const loading = ref(false);
const savingSettings = ref(false);
const busyMomentId = ref(null);
const busyCommentId = ref(null);
const busyImageId = ref(null);
const busyReportId = ref(null);
const busyVerificationId = ref(null);
const moments = ref([]);
const comments = ref([]);
const momentImages = ref([]);
const reports = ref([]);
const verifications = ref([]);
const auditLogs = ref([]);

const settingsForm = reactive({
  is_enabled: false,
  publishing_enabled: false,
  commenting_enabled: false,
  reactions_enabled: true,
  favorites_enabled: true,
  hot_list_enabled: false,
  featured_feed_enabled: false,
  require_real_name: true,
  require_manual_review_for_new_users: true,
  new_user_manual_review_count: 3,
  daily_post_limit: 20,
  daily_comment_limit: 80,
  max_images_per_post: 9,
  max_image_size_mb: 5,
  max_text_length: 2000,
  max_comment_length: 500,
  auto_hide_report_threshold: 3,
  hot_window_days: 7,
  hot_limit: 10,
  hot_like_weight: 2,
  hot_favorite_weight: 3,
  hot_comment_weight: 2,
  hot_report_penalty: 10,
  rules_summary: "",
});

const filters = reactive({
  status: "",
  search: "",
  commentStatus: "",
  imageStatus: "",
  imageSearch: "",
  reportStatus: "",
  phoneStatus: "",
});

const momentActions = reactive({});
const commentActions = reactive({});
const imageActions = reactive({});
const reportActions = reactive({});
const verificationActions = reactive({});

const switchItems = [
  { key: "is_enabled", label: "启用动态模块" },
  { key: "publishing_enabled", label: "允许发布动态" },
  { key: "commenting_enabled", label: "允许评论" },
  { key: "reactions_enabled", label: "允许点赞互动" },
  { key: "favorites_enabled", label: "允许收藏" },
  { key: "hot_list_enabled", label: "启用热门前十" },
  { key: "featured_feed_enabled", label: "启用站内精选" },
  { key: "require_real_name", label: "强制手机号验证" },
  { key: "require_manual_review_for_new_users", label: "新用户先审后发" },
];

const momentStatusOptions = [
  { value: "pending", label: "待审" },
  { value: "published", label: "已发布" },
  { value: "rejected", label: "驳回" },
  { value: "hidden", label: "隐藏" },
  { value: "deleted", label: "删除" },
];

const labelMap = {
  momentStatus: { pending: "待审", published: "已发布", rejected: "驳回", hidden: "隐藏", deleted: "删除" },
  commentStatus: { pending: "待审", visible: "可见", rejected: "驳回", hidden: "隐藏", deleted: "删除" },
  imageStatus: { pending: "待审", approved: "通过", rejected: "驳回", hidden: "隐藏" },
  reportStatus: { pending: "待处理", resolved: "已处理", rejected: "已驳回" },
  reportReason: {
    spam: "垃圾信息",
    porn: "色情",
    political: "涉政",
    violence: "暴力",
    abuse: "辱骂",
    privacy: "隐私",
    cheating: "作弊",
    irrelevant: "无关",
    other: "其他",
  },
  phoneStatus: {
    unverified: "未验证",
    pending: "认证中",
    verified: "已验证",
    rejected: "未通过",
    revoked: "撤销",
  },
  auditEvent: {
    create: "创建",
    update: "更新",
    approve: "通过",
    reject: "驳回",
    hide: "隐藏",
    delete: "删除",
    restore: "恢复",
    report: "举报",
    restrict: "限制",
    config: "配置",
    hot: "热门",
    verify: "验证",
  },
};

function formatDateTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}

const sections = [
  { id: "moments", title: "动态", pending: "pending" },
  { id: "comments", title: "评论", pending: "comments_pending" },
  { id: "images", title: "图片", pending: "images_pending" },
  { id: "reports", title: "举报", pending: "reports_pending" },
  { id: "verification", title: "手机验证", pending: "phone_pending" },
  { id: "permissions", title: "账号权限" },
  { id: "logs", title: "审计日志" },
  { id: "settings", title: "全局设置" },
];
const sources = {
  moments: { path: "/moments/", rows: moments, status: "status", search: "search", all: true },
  comments: { path: "/moment-comments/", rows: comments, status: "commentStatus", all: true },
  images: { path: "/moment-images/", rows: momentImages, status: "imageStatus", search: "imageSearch" },
  reports: { path: "/moment-reports/", rows: reports, status: "reportStatus" },
  verification: { path: "/phone-verifications/", rows: verifications, status: "phoneStatus" },
  logs: { path: "/moment-audit-logs/", rows: auditLogs },
};
const active = ref("moments");
const permissions = ref(null);
const requests = useRequestControllers();
const page = ref(1);
const hasNext = ref(false);
const listBusy = ref(false);
const listError = ref("");
const overviewError = ref(false);
const totals = ref(null);
const originalSettings = ref({});
const dirtySettings = computed(() => active.value === "settings" && Boolean(totals.value)
  && Object.keys(changedSettings(originalSettings.value, settingsForm)).length > 0);
const { confirmDiscard } = useUnsavedGuard(dirtySettings, {
  title: "放弃社区设置修改？", message: "返回其他分区后，未保存的开关和规则将丢失。",
});

async function loadOverview() {
  const req = requests.replace("overview");
  overviewError.value = false;
  try {
    const { data } = await api.get("/moments/overview/", { signal: req.signal });
    if (!requests.isCurrent("overview", req)) return;
    if (!data?.settings || !data.totals) throw new Error("Missing community overview");
    if (!dirtySettings.value) {
      for (const key of Object.keys(settingsForm)) settingsForm[key] = data.settings[key] ?? settingsForm[key];
      originalSettings.value = { ...settingsForm };
    }
    totals.value = data.totals;
  } catch {
    if (requests.isCurrent("overview", req)) overviewError.value = true;
  } finally {
    requests.release("overview", req);
  }
}

async function loadList(targetPage = 1) {
  const source = sources[active.value];
  requests.cancel("list");
  listError.value = "";
  listBusy.value = false;
  hasNext.value = false;
  page.value = targetPage;
  if (!source) return;
  const req = requests.replace("list");
  listBusy.value = true;
  const params = { page: targetPage, page_size: 20 };
  if (source.all) params.include_all = 1;
  if (source.status && filters[source.status]) params.status = filters[source.status];
  if (source.search && filters[source.search]) params.search = filters[source.search];
  try {
    const { data } = await api.get(source.path, { params, signal: req.signal });
    if (!requests.isCurrent("list", req)) return;
    const rows = Array.isArray(data) ? data : data?.results;
    if (!Array.isArray(rows)) throw new Error("Invalid list response");
    source.rows.value = rows;
    hasNext.value = Boolean(data?.next);
  } catch (error) {
    if (!requests.isCurrent("list", req)) return;
    listError.value = getErrorText(error, "记录加载失败，请重试。");
  } finally {
    if (requests.release("list", req)) listBusy.value = false;
  }
}

async function turnPage(targetPage) {
  await loadList(targetPage);
  await nextTick();
  goToReadingTarget(document.querySelector(".community-manager .card-block h3"));
}

async function selectSection(id) {
  if (active.value === id || savingSettings.value) return;
  if (permissions.value && !(await permissions.value.mayLeave())) return;
  if (dirtySettings.value) {
    if (!(await confirmDiscard({ confirmText: "放弃修改" }))) return;
    Object.assign(settingsForm, originalSettings.value);
  }
  // Do not leave old records or action choices attached to a different filter.
  const previous = sources[active.value];
  if (previous) previous.rows.value = [];
  for (const dict of [momentActions, commentActions, imageActions, reportActions, verificationActions]) {
    for (const key of Object.keys(dict)) delete dict[key];
  }
  active.value = id;
  await loadList();
}

async function loadAll() {
  if (loading.value || savingSettings.value || dirtySettings.value) return;
  loading.value = true;
  try {
    await Promise.all([loadOverview(), loadList()]);
  } finally {
    loading.value = false;
  }
}

async function saveSettings() {
  if (savingSettings.value || !dirtySettings.value) return;
  savingSettings.value = true;
  try {
    const patch = changedSettings(originalSettings.value, settingsForm);
    const { data } = await api.patch("/moment-settings/current/", patch);
    for (const key of Object.keys(settingsForm)) settingsForm[key] = data[key] ?? settingsForm[key];
    originalSettings.value = { ...settingsForm };
    ui.success("动态设置已保存");
    await loadOverview();
  } catch (error) {
    ui.error(getErrorText(error, "设置保存失败"));
  } finally {
    savingSettings.value = false;
  }
}

async function applyMomentAction(item) {
  const action = momentActions[item.id];
  if (!action || busyMomentId.value === item.id) return;
  const riskyLabels = {
    delete: { title: `确认删除动态 #${item.id}`, message: "删除后该动态将移出公开展示。", danger: true },
    reject: { title: `确认驳回动态 #${item.id}`, message: "驳回后该动态不再公开展示。", danger: true },
    hide: { title: `确认隐藏动态 #${item.id}`, message: "隐藏后普通用户无法浏览该动态。", danger: true },
    lock_comments: { title: `确认锁定动态 #${item.id} 的评论区`, message: "锁定后用户将无法继续在该动态下评论。", danger: false },
  };
  if (riskyLabels[action]) {
    const confirmed = await ui.confirm({ ...riskyLabels[action], confirmText: "确认执行", cancelText: "取消" });
    if (!confirmed) return;
  }
  busyMomentId.value = item.id;
  try {
    if (action === "delete") {
      await api.delete(`/moments/${item.id}/`);
    } else if (action === "approve") {
      await api.post(`/moments/${item.id}/approve/`, {});
    } else if (action === "reject") {
      await api.post(`/moments/${item.id}/reject/`, {});
    } else if (action === "hide") {
      await api.post(`/moments/${item.id}/hide/`, {});
    } else if (action === "restore") {
      await api.post(`/moments/${item.id}/restore/`, {});
    } else if (action === "hot_on") {
      await api.post(`/moments/${item.id}/set-hot/`, { allow_hot: true });
    } else if (action === "hot_off") {
      await api.post(`/moments/${item.id}/set-hot/`, { allow_hot: false });
    } else if (action === "feature_on") {
      await api.post(`/moments/${item.id}/set-hot/`, { is_featured: true });
    } else if (action === "feature_off") {
      await api.post(`/moments/${item.id}/set-hot/`, { is_featured: false });
    } else if (action === "lock_comments") {
      await api.post(`/moments/${item.id}/lock-comments/`, { locked: true });
    } else if (action === "unlock_comments") {
      await api.post(`/moments/${item.id}/lock-comments/`, { locked: false });
    }
    momentActions[item.id] = "";
    ui.success("操作已执行");
    await Promise.all([loadOverview(), loadList(page.value)]);
  } catch (error) {
    ui.error(getErrorText(error, "动态操作失败"));
  } finally {
    busyMomentId.value = null;
  }
}

async function applyCommentAction(item) {
  const action = commentActions[item.id];
  if (!action || busyCommentId.value === item.id) return;
  if (["delete", "reject", "hide"].includes(action)) {
    const label = { delete: "删除", reject: "驳回", hide: "隐藏" }[action];
    const confirmed = await ui.confirm({
      title: `确认${label}评论 #${item.id}`,
      message: `执行后该评论将不可公开展示。`,
      confirmText: `确认${label}`,
      cancelText: "取消",
      danger: true,
    });
    if (!confirmed) return;
  }
  busyCommentId.value = item.id;
  try {
    if (action === "delete") {
      await api.delete(`/moment-comments/${item.id}/`);
    } else if (action === "approve") {
      await api.post(`/moment-comments/${item.id}/approve/`, {});
    } else if (action === "reject") {
      await api.post(`/moment-comments/${item.id}/reject/`, {});
    } else if (action === "hide") {
      await api.post(`/moment-comments/${item.id}/hide/`, {});
    } else if (action === "restore") {
      await api.post(`/moment-comments/${item.id}/restore/`, {});
    }
    commentActions[item.id] = "";
    ui.success("操作已执行");
    await Promise.all([loadOverview(), loadList(page.value)]);
  } catch (error) {
    ui.error(getErrorText(error, "评论操作失败"));
  } finally {
    busyCommentId.value = null;
  }
}

async function applyImageAction(item) {
  const action = imageActions[item.id];
  if (!action || busyImageId.value === item.id) return;
  if (action === "reject" || action === "hide") {
    const label = action === "reject" ? "驳回" : "隐藏";
    const confirmed = await ui.confirm({
      title: `确认${label}图片 #${item.id}`,
      message: "图片被驳回或隐藏后，关联动态也会停止公开展示并进入待清理队列。",
      confirmText: `确认${label}`,
      cancelText: "取消",
      danger: true,
    });
    if (!confirmed) return;
  }
  busyImageId.value = item.id;
  try {
    if (action === "approve") {
      await api.post(`/moment-images/${item.id}/approve/`, {});
    } else if (action === "reject") {
      await api.post(`/moment-images/${item.id}/reject/`, {});
    } else if (action === "hide") {
      await api.post(`/moment-images/${item.id}/hide/`, {});
    } else if (action === "restore") {
      await api.post(`/moment-images/${item.id}/restore/`, {});
    } else if (action === "remoderate") {
      await api.post(`/moment-images/${item.id}/remoderate/`, {});
    }
    imageActions[item.id] = "";
    ui.success("图片操作已执行");
    await Promise.all([loadOverview(), loadList(page.value)]);
  } catch (error) {
    ui.error(getErrorText(error, "图片操作失败"));
  } finally {
    busyImageId.value = null;
  }
}

async function applyReportAction(item) {
  const action = reportActions[item.id];
  if (!action || busyReportId.value === item.id) return;
  if (action === "resolve") {
    const confirmed = await ui.confirm({
      title: "确认删除被举报目标并处理举报",
      message: "将会删除被举报的动态或评论，同时关闭该举报工单。",
      confirmText: "删除目标并处理",
      cancelText: "取消",
      danger: true,
    });
    if (!confirmed) return;
  }
  busyReportId.value = item.id;
  try {
    if (action === "resolve") {
      await api.post(`/moment-reports/${item.id}/resolve/`, { resolution_action: "delete_target" });
    } else if (action === "reject") {
      await api.post(`/moment-reports/${item.id}/reject/`, {});
    }
    reportActions[item.id] = "";
    ui.success("举报已处理");
    await Promise.all([loadOverview(), loadList(page.value)]);
  } catch (error) {
    ui.error(getErrorText(error, "举报处理失败"));
  } finally {
    busyReportId.value = null;
  }
}

async function applyVerificationAction(item) {
  const action = verificationActions[item.id];
  if (!action || busyVerificationId.value === item.id) return;
  const confirmCfg = {
    approve: {
      title: "确认手动通过手机号验证",
      message: `将绕过自动短信流程，直接授予「${item.user?.username || "该用户"}」手机号认证状态。`,
      confirmText: "确认通过",
      danger: false,
    },
    reject: {
      title: "确认异常拒绝该验证记录",
      message: "拒绝后用户需要重新发起手机号认证。",
      confirmText: "确认拒绝",
      danger: true,
    },
    revoke: {
      title: "确认撤销手机号认证",
      message: `撤销后「${item.user?.username || "该用户"}」将失去发帖所需的实名验证资格。`,
      confirmText: "确认撤销",
      danger: true,
    },
  }[action];
  if (confirmCfg) {
    const confirmed = await ui.confirm({ ...confirmCfg, cancelText: "取消" });
    if (!confirmed) return;
  }
  busyVerificationId.value = item.id;
  try {
    if (action === "approve") {
      await api.post(`/phone-verifications/${item.id}/approve/`, { manual_override: "CONFIRM" });
    } else if (action === "reject") {
      await api.post(`/phone-verifications/${item.id}/reject/`, {});
    } else if (action === "revoke") {
      await api.post(`/phone-verifications/${item.id}/revoke/`, {});
    }
    verificationActions[item.id] = "";
    ui.success("手机号验证状态已更新");
    await Promise.all([loadOverview(), loadList(page.value)]);
  } catch (error) {
    ui.error(getErrorText(error, "手机号验证状态更新失败"));
  } finally {
    busyVerificationId.value = null;
  }
}

function formatVerificationTrace(item) {
  const pieces = [
    item.provider || "-",
    item.provider_out_id || "-",
    item.provider_biz_id || "-",
    item.provider_request_id || "-",
    item.provider_status_message || "",
  ].filter(Boolean);
  return pieces.join(" / ");
}

function formatImageTrace(item) {
  const sizeKb = item.size_bytes ? `${Math.round(item.size_bytes / 1024)}KB` : "-";
  const thumbKb = item.thumbnail_size_bytes ? `${Math.round(item.thumbnail_size_bytes / 1024)}KB` : "-";
  const moderation = [
    item.moderation_provider || "未机审",
    item.moderation_decision || "-",
    item.moderation_risk_level || "-",
  ].join(" / ");
  return `${moderation} · 原图 ${sizeKb} · 缩略图 ${thumbKb} · ${item.moderation_summary || ""}`;
}

function reportTargetLabel(item) {
  const typeLabel = item.target_type === "comment" ? "评论" : "动态";
  const target = item.target_summary || item.moment?.content || item.comment?.content || `#${item.moment || item.comment || "-"}`;
  return `${typeLabel}：${target}`;
}

onMounted(() => {
  loadAll();
});
</script>

<style scoped>
.manager-stack {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  min-width: 0;
  overflow-wrap: anywhere;
  gap: 14px;
}

.manager-stack > p, .card-block h3, .settings-panel h3 { margin: 0; }
.manager-stack > .meta { color: var(--text-soft); }
.card-block h3 { font-size: 1rem; }
.card-block .panel-title { margin-bottom: 10px; }

.section-head,
.panel-title,
.toolbar,
.filter-row,
.action-inline {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.section-head,
.panel-title {
  justify-content: space-between;
}

.sections {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
.sections button {
  display: inline-flex;
  justify-content: center;
  align-items: center;
  gap: 5px;
  border: 1px solid var(--hairline-strong);
  border-radius: var(--radius-sm);
  padding: 10px 6px;
  color: var(--text-soft);
  background: var(--surface-soft);
  font: 600 .89rem/1.5 var(--font-body);
  cursor: pointer;
}
.sections button:is(:hover,[aria-pressed="true"]) {
  color: var(--text-strong);
  background: var(--accent-soft);
  border-color: var(--accent);
}
.section-head h2 { margin: 0; font-size: 1.05rem; }
.panel-title h3 { scroll-margin-top: 90px; }
.pages { display: flex; justify-content: center; align-items: center; gap: 10px; }
.warning { border-left: 3px solid var(--danger); padding: 10px; }
@media (max-width: 720px) {
  .sections { gap: 5px; }
  .sections button { font-size: .81rem; padding: 7px 3px; min-width: 0; flex-wrap: wrap; }
}
@media (max-width: 374px) {
  .sections { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}

.tabular-nums {
  font-variant-numeric: tabular-nums;
}

.settings-panel,
.card-block {
  border: 1px solid var(--hairline);
  border-radius: 16px;
  background: var(--surface-strong);
  box-shadow: var(--shadow-sm);
  padding: 14px;
}

.switch-grid,
.form-grid {
  display: grid;
  gap: 10px;
}

.switch-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin: 12px 0;
}

.form-grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.rules-block {
  display: grid;
  gap: 6px;
  margin-top: 12px;
}

.rules-block span,
.form-grid label span {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-soft);
}

.input,
.select,
.textarea {
  width: 100%;
  border: 1px solid var(--hairline);
  border-radius: 12px;
  background: var(--surface);
  color: var(--text-strong);
  font: inherit;
  padding: 10px 12px;
}

.textarea {
  min-height: 120px;
  resize: vertical;
}

.compact {
  max-width: 180px;
}

.mobile-label { display: none; }

.table-shell {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 8px;
  min-width: 0;
  overflow-x: auto;
}

.table-row {
  display: grid;
  grid-template-columns: 120px minmax(220px, 1fr) 90px 140px 220px;
  gap: 10px;
  align-items: center;
  min-width: 0;
  border: 1px solid var(--hairline);
  border-radius: 12px;
  padding: 10px 12px;
}

.image-table-row {
  grid-template-columns: 64px 114px minmax(90px, 1fr) 72px minmax(110px, 1fr) 192px;
}

.image-thumb {
  width: 56px;
  height: 56px;
  object-fit: cover;
  border-radius: 10px;
  border: 1px solid var(--hairline);
  background: var(--surface-muted);
}

.image-thumb--empty {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--text-quiet);
  font-size: 12px;
}

.table-head {
  border-color: transparent;
  background: var(--surface-muted);
  font-size: 13px;
  font-weight: 800;
  color: var(--text-soft);
}

.ellipsis {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.empty {
  color: var(--text-quiet);
  text-align: center;
}

@media (max-width: 1180px) {
  .switch-grid,
  .form-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .table-row {
    grid-template-columns: 110px minmax(180px, 1fr) 80px 110px 180px;
  }

  .image-table-row {
    grid-template-columns: 64px 140px minmax(180px, 1fr) 80px minmax(180px, 1fr) 180px;
  }
}

@media (max-width: 760px) {
  .manager-stack { gap: 10px; }
  .filter-row { width: 100%; }
  .filter-row .compact { flex: 1 1 110px; max-width: 100%; }
  .table-row .action-inline .compact { flex: 1 1 7rem; max-width: 100%; }
  .card-block { padding: 12px; }

  .settings-panel, .card-block, .form-grid > *, .filter-row > * {
    min-width: 0;
    max-width: 100%;
  }

  .switch-grid,
  .form-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 1120px) {
  .table-head { display: none; }
  .mobile-label {
    display: block;
    margin-bottom: 2px;
    color: var(--text-soft);
    font-size: 0.78rem;
  }
  .table-row {
    min-width: 0;
    grid-template-columns: minmax(0, 1fr);
    gap: 6px;
    align-items: start;
  }

  .table-row > * { min-width: 0; }
  .table-row .ellipsis { overflow: visible; white-space: normal; }
  .table-row .action-inline { border-top: 1px solid var(--hairline); padding-top: 8px; }
}
</style>
