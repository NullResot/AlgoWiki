<template>
  <section class="wiki-layout">
    <aside class="wiki-toc">
      <ChapterNavigation
        ref="chapterNavigation"
        v-model:open="mobileTocOpen"
        :items="chapterTocVisibleItems"
        :active-id="activeNavigationId"
        :loading="loadingArticles"
        @toggle="toggleTocExpand"
        @select="handleTocNodeClick"
      />
    </aside>

    <div class="wiki-main">
      <header class="wiki-head">
        <div class="wiki-trail">
          <IconBookOpen :size="16" /> 竞赛 Wiki
          <IconChevronRight :size="16" /> {{ currentCategoryName }}
        </div>
      </header>

      <section v-if="auth.isSchoolOrHigher" class="publish-zone">
        <UButton variant="ghost" color="neutral"
          class="collapse-btn"
          type="button"
          :aria-expanded="showPublish"
          @click="showPublish = !showPublish"
        >
          <span>{{ showPublish ? "收起发布面板" : "展开快速发布" }}</span>
          <span class="aw-chevron" :class="{ 'is-open': showPublish }" aria-hidden="true">›</span>
        </UButton>
        <Transition name="aw-collapse">
          <div v-if="showPublish" class="publish-panel">
            <div class="publish-row">
              <UInput variant="none"
                class="field-shell" :ui="{ base: 'input' }"
                v-model="createForm.title"
                placeholder="文章标题" />
              <FieldSelect class="select" v-model="createForm.category"
                :items="[{ label: '选择分类', value: '' }, ...(eligibleCategories).map(item => ({ label: (formatCategoryLabel(item.name)), value: item.id }))]" />
            </div>
            <UTextarea variant="none"
              class="field-shell" :ui="{ base: 'textarea' }"
              v-model="createForm.summary"
              placeholder="摘要（选填）" />
            <UTextarea variant="none"
              class="field-shell" :ui="{ base: 'textarea' }"
              v-model="createForm.content_md"
              placeholder="Markdown 正文" />
            <UButton class="btn btn-accent" type="button" :disabled="publishingArticle" @click="createArticle">
              {{ publishingArticle ? "发布中..." : "发布" }}
            </UButton>
          </div>
        </Transition>
      </section>

      <section class="chapter-view" :class="{ 'is-loading': loadingArticles && visibleChapterArticles.length }">
        <SkeletonBlock
          v-if="loadingArticles && !visibleChapterArticles.length"
          :lines="6"
          :line-height="18"
          label="正在加载章节内容"
        />
        <EmptyErrorState
          v-else-if="articlesError && !visibleChapterArticles.length"
          tone="error"
          title="章节内容加载失败"
          :description="articlesError"
          action-label="重新加载"
          :busy="loadingArticles"
          @action="loadArticles"
        />
        <template v-else>
          <div
            v-for="item in visibleChapterArticles"
            :key="item.id"
            class="chapter-article-block"
            :id="`chapter-article-${item.id}`"
          >
            <ArticlePage
              :id="item.id"
              :article-data="item"
              :embedded="true"
              @deleted="handleEmbeddedArticleDeleted"
            />
          </div>
          <p v-if="usingDemoArticles" class="chapter-demo-tip">
            当前展示的是开发环境演示正文，用于验收目录、表格和代码块样式。
          </p>
          <EmptyErrorState
            v-if="!chapterArticles.length"
            title="当前章节暂无可展示内容"
            description="该分类下还没有已发布的条目，你可以切换左侧其他章节浏览。"
          />
        </template>
      </section>
    </div>
  </section>
</template>

<script setup>
import ChapterNavigation from "../components/ChapterNavigation.vue";
import { BookOpen as IconBookOpen, ChevronRight as IconChevronRight } from "@lucide/vue";
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  watch,
} from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import EmptyErrorState from "../components/EmptyErrorState.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import { useRequestControllers } from "../composables/useRequestControllers";
import api from "../services/api";
import { isRequestCanceled } from "../services/api";
import { ARTICLE_HEADING_ID_PREFIX } from "../services/markdown";
import { headingScrollBehavior, safeScrollTo } from "../utils/motion";
import {
  DEMO_WIKI_CATEGORY,
  buildDemoWikiArticle,
} from "../content/demoContent";
import ArticlePage from "./ArticlePage.vue";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const ui = useUiStore();
const requests = useRequestControllers();

const categories = ref([]);
const articles = ref([]);
const loadingArticles = ref(true);
const articlesError = ref("");
const publishingArticle = ref(false);
const loadedCategoryKey = ref("");
const mobileTocOpen = ref(false);
const showPublish = ref(false);
const syncingRoute = ref(false);
const fallbackSummary = ref(null);
const schemaErrorShown = ref(false);
const fallbackNotices = reactive({
  categories: false,
  articles: false,
});

const filters = reactive({
  category:
    typeof route.query.category === "string" ? route.query.category : "",
});
const selectedChapterArticleId = ref(
  typeof route.query.article === "string" ? route.query.article : "",
);

const pagination = reactive({
  count: 0,
});

const createForm = reactive({
  title: "",
  category: "",
  summary: "",
  content_md: "",
});

function formatCategoryLabel(value) {
  return String(value || "")
    .replace(/^\s*\d+(?:\.\d+)*\s*[.．、]\s*/u, "")
    .trim();
}

const currentCategoryName = computed(() => {
  if (currentCategory.value)
    return formatCategoryLabel(currentCategory.value.name);
  return "全部条目";
});

const usingDemoCategory = computed(
  () => Boolean(import.meta.env.DEV) && !categories.value.length,
);
const effectiveCategories = computed(() =>
  usingDemoCategory.value ? [DEMO_WIKI_CATEGORY] : categories.value,
);
const usingDemoArticles = computed(
  () => Boolean(import.meta.env.DEV) && !articles.value.length && !loadingArticles.value && !articlesError.value,
);
const eligibleCategories = computed(() =>
  auth.isManager
    ? categories.value
    : categories.value.filter(
        (item) => !item?.moderation_scope || item.moderation_scope === "school",
      ),
);
const currentCategory = computed(
  () =>
    effectiveCategories.value.find((item) => isCategoryActive(item)) || null,
);

const chapterCategories = computed(() => {
  return effectiveCategories.value
    .filter((item) => item?.slug && !item.parent && item.is_visible !== false)
    .sort(sortCategories);
});

const chapterArticles = computed(() => {
  if (articles.value.length) {
    return [...articles.value].sort((left, right) => {
      const orderDelta =
        Number(left.display_order || 0) - Number(right.display_order || 0);
      if (orderDelta !== 0) return orderDelta;
      return Number(left.id || 0) - Number(right.id || 0);
    });
  }
  if (!usingDemoArticles.value) {
    return [];
  }
  return [buildDemoWikiArticle(currentCategory.value || DEMO_WIKI_CATEGORY)];
});
const selectedChapterArticle = computed(() => {
  if (!chapterArticles.value.length) return null;
  const selectedId = String(selectedChapterArticleId.value || "");
  if (selectedId) {
    const matched = chapterArticles.value.find(
      (item) => String(item?.id || "") === selectedId,
    );
    if (matched) return matched;
  }
  return chapterArticles.value[0] || null;
});
const visibleChapterArticles = computed(() =>
  selectedChapterArticle.value ? [selectedChapterArticle.value] : [],
);
const chapterTocTree = computed(() =>
  buildChapterTocTree(chapterArticles.value),
);
const chapterTocExpandedIds = ref(new Set());
const activeChapterAnchorId = ref("");
const chapterNavigation = ref(null);
const activeNavigationId = computed(() => {
  const selected = chapterTocVisibleItems.value.filter(isSelectedChapterNode);
  const active = selected.find(node => node.anchorId === activeChapterAnchorId.value);
  return (active ?? selected.find(node => node.depth === 0))?.id;
});
const PAGE_SCROLL_TOP_OFFSET = 92;
const PAGE_SCROLL_REVEAL_PADDING = 20;
const PAGE_SCROLL_BOTTOM_PADDING = 20;
let chapterScrollRafId = 0;
let chapterActiveLockUntil = 0;
let chapterLastScrollY = 0;
let chapterHeadingOffsetList = [];
let chapterHeadingOffsetMap = new Map();
let anchorRevealTimerId = 0;
const categoryScrollPositions = new Map();
const chapterTocVisibleItems = computed(() =>
  flattenVisibleChapterToc(
    chapterTocTree.value,
    chapterTocExpandedIds.value,
  ),
);
const categoryDirectoryExpandedIds = ref(new Set());
const categoryDirectoryTree = computed(() =>
  buildCategoryDirectoryTree(effectiveCategories.value),
);
const categoryDirectoryVisibleItems = computed(() =>
  flattenVisibleCategoryDirectory(
    categoryDirectoryTree.value,
    categoryDirectoryExpandedIds.value,
  ),
);

async function loadCategories() {
  const controller = requests.replace("categories");
  try {
    const { data } = await api.get("/categories/", {
      signal: controller.signal,
    });
    if (!requests.isCurrent("categories", controller)) return;
    categories.value = data.results || data;
  } catch (error) {
    if (
      isRequestCanceled(error) ||
      !requests.isCurrent("categories", controller)
    )
      return;
    try {
      const summary = await loadSummaryFallback(controller.signal);
      if (!requests.isCurrent("categories", controller)) return;
      categories.value = summary.categories || [];
      if (!fallbackNotices.categories) {
        ui.info("分类接口异常，已使用降级数据");
        fallbackNotices.categories = true;
      }
    } catch (fallbackError) {
      notifyLoadError(
        fallbackError,
        "分类加载失败，请确认后端服务已启动并执行 migrate",
      );
    }
  } finally {
    requests.release("categories", controller);
  }
}

function applyQueryToState() {
  filters.category =
    typeof route.query.category === "string" ? route.query.category : "";
  selectedChapterArticleId.value =
    typeof route.query.article === "string" ? route.query.article : "";
}

function buildParams() {
  const params = {};
  if (filters.category) params.category = filters.category;
  return params;
}

async function loadArticles() {
  const controller = requests.replace("articles");
  const requestCategoryKey = String(filters.category || "");
  loadingArticles.value = true;
  articlesError.value = "";
  try {
    const params = buildParams();
    const items = [];
    let page = 1;
    let totalCount = 0;

    while (true) {
      const { data } = await api.get("/articles/", {
        params: {
          ...params,
          page,
          order: "display",
        },
        signal: controller.signal,
      });
      if (!requests.isCurrent("articles", controller)) return;
      const pageItems = data.results || data;
      items.push(...pageItems);
      totalCount = Number.isFinite(data?.count) ? data.count : items.length;

      if (!Array.isArray(data?.results) || !data?.next) break;
      const nextPage = Number(
        new URL(data.next, window.location.origin).searchParams.get("page") ||
          "0",
      );
      if (!nextPage || nextPage === page) break;
      page = nextPage;
    }

    articles.value = items;
    pagination.count = totalCount || items.length;
    loadedCategoryKey.value = requestCategoryKey;
    ensureSelectedChapterArticle();
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("articles", controller))
      return;
    try {
      const summary = await loadSummaryFallback(controller.signal);
      if (!requests.isCurrent("articles", controller)) return;
      const fallbackItems = filterFallbackArticles(
        summary.featured_articles || [],
      );
      articles.value = fallbackItems;
      pagination.count = fallbackItems.length;
      loadedCategoryKey.value = requestCategoryKey;
      ensureSelectedChapterArticle();
      if (!fallbackNotices.articles) {
        ui.info("条目接口异常，已使用降级数据");
        fallbackNotices.articles = true;
      }
    } catch (fallbackError) {
      articlesError.value = getErrorText(
        fallbackError,
        "条目加载失败，请确认后端服务已启动并执行 migrate",
      );
      notifyLoadError(fallbackError, articlesError.value);
    }
  } finally {
    if (requests.isCurrent("articles", controller)) {
      loadingArticles.value = false;
    }
    requests.release("articles", controller);
  }
}

async function loadSummaryFallback(signal) {
  if (fallbackSummary.value) return fallbackSummary.value;
  const { data } = await api.get("/home/summary/", { signal });
  fallbackSummary.value = data;
  return data;
}

function sortCategories(a, b) {
  const orderDelta = Number(a?.order || 0) - Number(b?.order || 0);
  if (orderDelta !== 0) return orderDelta;
  return String(a?.name || "").localeCompare(
    String(b?.name || ""),
    "zh-Hans-CN",
  );
}

function stripInlineMarkdown(text) {
  return String(text || "")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, "$1")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, "[图片]")
    .trim();
}

function normalizeAnchorText(text) {
  return String(text || "")
    .trim()
    .toLowerCase()
    .replace(/[^\w\u4e00-\u9fa5\s-]/g, "")
    .replace(/\s+/g, "-")
    .slice(0, 64);
}

function parseArticleHeadingLines(contentMd) {
  const lines = String(contentMd || "").split(/\r?\n/);
  const items = [];
  let index = 0;
  let fencedCode = null;
  for (const line of lines) {
    const fenceMatch = line.match(/^\s{0,3}(`{3,}|~{3,})/);
    if (fenceMatch) {
      const marker = fenceMatch[1];
      const markerChar = marker[0];
      if (!fencedCode) {
        fencedCode = { char: markerChar, length: marker.length };
      } else if (
        markerChar === fencedCode.char &&
        marker.length >= fencedCode.length
      ) {
        fencedCode = null;
      }
      continue;
    }
    if (fencedCode) continue;
    const match = line.match(/^(#{1,6})\s+(.+)$/);
    if (!match) continue;
    const level = match[1].length;
    const text = stripInlineMarkdown(match[2]);
    if (!text) continue;
    index += 1;
    items.push({ level, text, index });
  }
  return items;
}

function normalizeHeadingAnchorId(text, articleId, counts) {
  const base = normalizeAnchorText(text) || "section";
  const count = counts.get(base) || 0;
  const nextCount = count + 1;
  counts.set(base, nextCount);
  const normalizedId = nextCount === 1 ? base : `${base}-${nextCount}`;
  return ARTICLE_HEADING_ID_PREFIX + `article-${articleId}-${normalizedId}`;
}

function isSelectedChapterNode(node) {
  if (!node?.articleId || !selectedChapterArticle.value?.id) return false;
  return String(node.articleId) === String(selectedChapterArticle.value.id);
}

function getSelectedChapterRootNode() {
  const selectedId = String(selectedChapterArticle.value?.id || "");
  if (!selectedId) return null;
  return (
    chapterTocTree.value.find(
      (node) => String(node.articleId || "") === selectedId,
    ) || null
  );
}

function ensureSelectedChapterArticle() {
  if (!chapterArticles.value.length) return false;
  const nextId = String(selectedChapterArticle.value?.id || "");
  if (!nextId || selectedChapterArticleId.value === nextId) return false;
  selectedChapterArticleId.value = nextId;
  return true;
}

function buildHeadingTree(articleItem) {
  const articleId = articleItem?.id;
  const root = {
    id: `a-${articleId}-root`,
    articleId,
    level: 0,
    text: String(articleItem?.title || "未命名条目").trim() || "未命名条目",
    anchorId: `chapter-article-${articleId}`,
    children: [],
  };
  const stack = [root];
  const headingIdCounts = new Map();
  const items = parseArticleHeadingLines(articleItem?.content_md);

  for (const item of items) {
    if (item === items[0] && String(item.text || "").trim() === root.text) {
      normalizeHeadingAnchorId(item.text, articleId, headingIdCounts);
      continue;
    }
    const node = {
      id: `a-${articleId}-h-${item.index}`,
      articleId,
      text: item.text,
      level: item.level,
      anchorId: normalizeHeadingAnchorId(item.text, articleId, headingIdCounts),
      children: [],
    };

    while (stack.length && stack[stack.length - 1].level >= node.level) {
      stack.pop();
    }

    const parent = stack[stack.length - 1] || root;
    parent.children.push(node);
    stack.push(node);
  }

  return root;
}

function buildChapterTocTree(chapterItems) {
  return chapterItems.map((item) => buildHeadingTree(item));
}

function findTocNodeById(nodes, targetId) {
  for (const node of nodes) {
    if (node.id === targetId) return node;
    if (node.children?.length) {
      const nested = findTocNodeById(node.children, targetId);
      if (nested) return nested;
    }
  }
  return null;
}

function collectDescendantIds(node, bucket = new Set()) {
  for (const child of node?.children || []) {
    bucket.add(child.id);
    if (child.children?.length) collectDescendantIds(child, bucket);
  }
  return bucket;
}

function flattenVisibleChapterToc(
  nodes,
  expandedIds,
  depth = 0,
  output = [],
) {
  for (const node of nodes) {
    const hasChildren = node.children.length > 0;
    const isExpanded = expandedIds.has(node.id);
    output.push({
      id: node.id,
      articleId: node.articleId,
      level: node.level,
      text: node.text,
      depth,
      hasChildren,
      isExpanded,
      anchorId: node.anchorId,
    });
    if (hasChildren && isExpanded) {
      flattenVisibleChapterToc(
        node.children,
        expandedIds,
        depth + 1,
        output,
      );
    }
  }
  return output;
}

function flattenMajorChapterNodes(nodes, output = []) {
  for (const node of nodes) {
    output.push({
      id: node.id,
      articleId: node.articleId,
      text: node.text,
      level: node.level,
      anchorId: node.anchorId,
      children: node.children,
    });
    if (node.children?.length) {
      flattenMajorChapterNodes(node.children, output);
    }
  }
  return output;
}

function buildDefaultExpandedIds(tree) {
  void tree;
  return new Set();
}

function buildCategoryDirectoryTree(list) {
  const visible = [...list]
    .filter((item) => item?.is_visible !== false)
    .sort(sortCategories);
  const nodesById = new Map(
    visible.map((item) => [
      item.id,
      {
        id: `category-${item.id}`,
        categoryId: item.id,
        slug: item.slug,
        text: item.name,
        parent: item.parent,
        children: [],
      },
    ]),
  );
  const roots = [];
  for (const item of visible) {
    const node = nodesById.get(item.id);
    if (!node) continue;
    const parentNode = item.parent ? nodesById.get(item.parent) : null;
    if (parentNode) {
      parentNode.children.push(node);
    } else {
      roots.push(node);
    }
  }
  return roots;
}

function flattenVisibleCategoryDirectory(
  nodes,
  expandedIds,
  depth = 0,
  output = [],
) {
  for (const node of nodes) {
    const hasChildren = node.children.length > 0;
    const isExpanded = expandedIds.has(node.id);
    const isActive = isCategoryActive({ id: node.categoryId, slug: node.slug });
    output.push({
      id: node.id,
      text: node.text,
      depth,
      hasChildren,
      isExpanded,
      isActive,
      categoryId: node.categoryId,
      slug: node.slug,
    });
    if (hasChildren && isExpanded) {
      flattenVisibleCategoryDirectory(
        node.children,
        expandedIds,
        depth + 1,
        output,
      );
    }
  }
  return output;
}

function buildDefaultCategoryExpandedIds(tree) {
  const expanded = new Set();
  const activeCategoryId = currentCategory.value?.id || null;

  function walk(nodes) {
    let branchHasActive = false;
    for (const node of nodes) {
      const childHasActive = walk(node.children || []);
      const isActive =
        activeCategoryId &&
        Number(node.categoryId) === Number(activeCategoryId);
      if (
        node.children.length &&
        (depthShouldExpand(node, node.children) || childHasActive || isActive)
      ) {
        expanded.add(node.id);
      }
      if (isActive || childHasActive) {
        branchHasActive = true;
      }
    }
    return branchHasActive;
  }

  walk(tree);
  return expanded;
}

function depthShouldExpand(node) {
  return !node.parent;
}

function isTocExpanded(id) {
  if (!id) return false;
  return chapterTocExpandedIds.value.has(id);
}

function toggleTocExpand(id) {
  if (!id) return;
  const node = findTocNodeById(chapterTocTree.value, id);
  const next = new Set(chapterTocExpandedIds.value);
  if (next.has(id)) {
    next.delete(id);
    if (node) {
      const descendants = collectDescendantIds(node);
      descendants.forEach((descendantId) => next.delete(descendantId));
    }
  } else {
    next.add(id);
  }
  chapterTocExpandedIds.value = next;
}

async function handleTocNodeClick(node) {
  if (!node) return;
  if (isCompactViewport() || window.innerWidth <= 1200) {
    mobileTocOpen.value = false;
    await nextTick();
  }
  const nextArticleId = String(node.articleId || "");
  const articleChanged =
    nextArticleId &&
    String(selectedChapterArticle.value?.id || "") !== nextArticleId;
  if (articleChanged) {
    saveCurrentCategoryScrollPosition();
    selectedChapterArticleId.value = nextArticleId;
    await syncRoute();
    await nextTick();
  }
  if (node.hasChildren && !isTocExpanded(node.id)) {
    toggleTocExpand(node.id);
    await nextTick();
  }
  chapterActiveLockUntil = Date.now() + 1100;
  chapterLastScrollY = typeof window !== "undefined" ? window.scrollY : 0;
  activeChapterAnchorId.value = node.anchorId;
  scrollToAnchor(node.anchorId);
}

function getCurrentCategoryScrollKey() {
  const articleId = selectedChapterArticle.value?.id
    ? `article:${selectedChapterArticle.value.id}`
    : "article:none";
  if (filters.category) return `${String(filters.category)}::${articleId}`;
  if (currentCategory.value?.slug)
    return `${String(currentCategory.value.slug)}::${articleId}`;
  if (currentCategory.value?.id)
    return `${String(currentCategory.value.id)}::${articleId}`;
  return articleId;
}

function saveCurrentCategoryScrollPosition() {
  if (typeof window === "undefined") return;
  const key = getCurrentCategoryScrollKey();
  if (!key) return;
  categoryScrollPositions.set(key, window.scrollY || 0);
}

function restoreCurrentCategoryScrollPosition() {
  if (typeof window === "undefined") return;
  const key = getCurrentCategoryScrollKey();
  const nextTop =
    key && categoryScrollPositions.has(key)
      ? Number(categoryScrollPositions.get(key) || 0)
      : 0;
  window.scrollTo({ top: nextTop, behavior: "auto" });
  chapterLastScrollY = nextTop;
}

function scrollToAnchor(anchorId) {
  if (!anchorId) return;
  const node = document.getElementById(anchorId);
  if (!node) return;
  if (anchorRevealTimerId) {
    window.clearTimeout(anchorRevealTimerId);
    anchorRevealTimerId = 0;
  }
  const safeTop = PAGE_SCROLL_TOP_OFFSET + PAGE_SCROLL_REVEAL_PADDING;
  const targetTop = Math.max(
    0,
    window.scrollY + node.getBoundingClientRect().top - safeTop,
  );
  safeScrollTo({
    top: targetTop,
    behavior: headingScrollBehavior(targetTop - window.scrollY, window.innerHeight),
  });

  anchorRevealTimerId = window.setTimeout(() => {
    anchorRevealTimerId = 0;
    rebuildChapterHeadingOffsets();
    scheduleActiveAnchorSync();
  }, 360);
}

function isCompactViewport() {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function")
    return false;
  return window.matchMedia("(max-width: 900px)").matches;
}

function rebuildChapterHeadingOffsets() {
  if (typeof window === "undefined") {
    chapterHeadingOffsetList = [];
    chapterHeadingOffsetMap = new Map();
    return;
  }
  const allNodes = flattenMajorChapterNodes(chapterTocTree.value);
  const headingItems = allNodes
    .map((node) => ({
      anchorId: node.anchorId,
      element: document.getElementById(node.anchorId),
    }))
    .filter((item) => item.element);
  const scrollY = window.scrollY || 0;
  const nextList = [];
  const nextMap = new Map();
  for (const item of headingItems) {
    const top = item.element.getBoundingClientRect().top + scrollY;
    nextList.push({ anchorId: item.anchorId, top });
    nextMap.set(item.anchorId, top);
  }
  nextList.sort((left, right) => left.top - right.top);
  chapterHeadingOffsetList = nextList;
  chapterHeadingOffsetMap = nextMap;
}

function findHeadingIndexByTop(targetTop) {
  let low = 0;
  let high = chapterHeadingOffsetList.length - 1;
  let answer = -1;
  while (low <= high) {
    const middle = (low + high) >> 1;
    if (chapterHeadingOffsetList[middle].top <= targetTop) {
      answer = middle;
      low = middle + 1;
    } else {
      high = middle - 1;
    }
  }
  return answer;
}

function pickActiveAnchorFromViewport() {
  if (!chapterHeadingOffsetList.length) return "";

  const currentScrollY = typeof window !== "undefined" ? window.scrollY : 0;
  const activationTop =
    currentScrollY +
    PAGE_SCROLL_TOP_OFFSET +
    Math.min(220, Math.max(120, window.innerHeight * 0.28));
  const scrollingDown = currentScrollY >= chapterLastScrollY;
  chapterLastScrollY = currentScrollY;

  const candidateIndex = findHeadingIndexByTop(activationTop);
  if (candidateIndex < 0) {
    return chapterHeadingOffsetList[0]?.anchorId || "";
  }

  let nextAnchorId = chapterHeadingOffsetList[candidateIndex]?.anchorId || "";
  const currentAnchorId = activeChapterAnchorId.value;
  const currentTop = chapterHeadingOffsetMap.get(currentAnchorId);
  if (
    Number.isFinite(currentTop) &&
    Math.abs(currentTop - activationTop) < 56
  ) {
    return currentAnchorId;
  }

  if (!scrollingDown && candidateIndex > 0) {
    const currentCandidateTop = chapterHeadingOffsetList[candidateIndex].top;
    const previousCandidateTop =
      chapterHeadingOffsetList[candidateIndex - 1].top;
    if (
      activationTop - previousCandidateTop < 26 &&
      currentCandidateTop - activationTop > 26
    ) {
      nextAnchorId = chapterHeadingOffsetList[candidateIndex - 1].anchorId;
    }
  }

  return nextAnchorId;
}

function syncActiveAnchorByViewport() {
  if (Date.now() < chapterActiveLockUntil) return;
  const nextAnchorId = pickActiveAnchorFromViewport();
  if (!nextAnchorId || nextAnchorId === activeChapterAnchorId.value) return;
  activeChapterAnchorId.value = nextAnchorId;
}

function scheduleActiveAnchorSync() {
  if (typeof window === "undefined") return;
  if (chapterScrollRafId) return;
  chapterScrollRafId = window.requestAnimationFrame(() => {
    chapterScrollRafId = 0;
    saveCurrentCategoryScrollPosition();
    syncActiveAnchorByViewport();
  });
}

function handleWindowScroll() {
  saveCurrentCategoryScrollPosition();
  scheduleActiveAnchorSync();
}

function stopChapterScrollSync() {
  if (typeof window !== "undefined") {
    window.removeEventListener("scroll", handleWindowScroll);
    window.removeEventListener("resize", handleChapterViewportResize);
  }
  if (chapterScrollRafId) {
    window.cancelAnimationFrame(chapterScrollRafId);
    chapterScrollRafId = 0;
  }
  if (anchorRevealTimerId) {
    window.clearTimeout(anchorRevealTimerId);
    anchorRevealTimerId = 0;
  }
}

function handleChapterViewportResize() {
  rebuildChapterHeadingOffsets();
  scheduleActiveAnchorSync();
}

function startChapterScrollSync() {
  stopChapterScrollSync();
  chapterLastScrollY = typeof window !== "undefined" ? window.scrollY : 0;
  rebuildChapterHeadingOffsets();
  if (!chapterHeadingOffsetList.length) return;

  if (typeof window !== "undefined") {
    window.addEventListener("scroll", handleWindowScroll, {
      passive: true,
    });
    window.addEventListener("resize", handleChapterViewportResize, {
      passive: true,
    });
  }

  scheduleActiveAnchorSync();
}

function isCategoryActive(item) {
  if (!filters.category) return false;
  return filters.category === String(item.id) || filters.category === item.slug;
}

async function selectCategory(node) {
  if (!node) return;
  saveCurrentCategoryScrollPosition();
  filters.category = node.slug || String(node.categoryId || "");
  selectedChapterArticleId.value = "";
  await syncRoute();
}

function toggleCategoryExpand(id) {
  if (!id) return;
  const next = new Set(categoryDirectoryExpandedIds.value);
  if (next.has(id)) {
    next.delete(id);
  } else {
    next.add(id);
  }
  categoryDirectoryExpandedIds.value = next;
}

function ensureDefaultCategory() {
  if (filters.category) return false;
  const firstChapter = chapterCategories.value[0];
  if (!firstChapter) return false;
  filters.category = firstChapter.slug || String(firstChapter.id);
  return true;
}

function filterFallbackArticles(source) {
  let items = [...source];
  if (filters.category) {
    let categoryId = null;
    if (/^\d+$/.test(filters.category)) {
      categoryId = Number(filters.category);
    } else {
      const matchedCategory = categories.value.find(
        (item) => item.slug === filters.category,
      );
      if (matchedCategory) categoryId = matchedCategory.id;
    }
    if (categoryId !== null) {
      items = items.filter((item) => Number(item.category) === categoryId);
    }
  }
  return items;
}

async function syncRoute() {
  syncingRoute.value = true;
  await router.replace({
    name: "wiki",
    query: {
      ...(filters.category ? { category: filters.category } : {}),
      ...(selectedChapterArticleId.value
        ? { article: selectedChapterArticleId.value }
        : {}),
    },
  });
  syncingRoute.value = false;
}

async function createArticle() {
  if (publishingArticle.value) return;
  if (!createForm.title || !createForm.category || !createForm.content_md) {
    ui.info("请填写标题、分类和正文");
    return;
  }

  publishingArticle.value = true;
  try {
    await api.post("/articles/", {
      title: createForm.title,
      category: Number(createForm.category),
      summary: createForm.summary,
      content_md: createForm.content_md,
    });

    createForm.title = "";
    createForm.category = currentCategory.value?.id || "";
    createForm.summary = "";
    createForm.content_md = "";
    showPublish.value = false;
    ui.success("条目发布成功");
    await loadArticles();
  } catch (error) {
    ui.error(getErrorText(error, "条目发布失败"));
  } finally {
    publishingArticle.value = false;
  }
}

async function handleEmbeddedArticleDeleted() {
  await loadArticles();
}

function getErrorText(error, fallback = "操作失败") {
  const payload = error?.response?.data;
  if (!payload) {
    if (error?.message) return `${fallback}（${error.message}）`;
    return fallback;
  }
  if (typeof payload === "string") return payload;
  if (typeof payload.detail === "string") return payload.detail;
  if (Array.isArray(payload)) return payload.join("；");
  if (typeof payload === "object") {
    const parts = [];
    for (const [field, value] of Object.entries(payload)) {
      if (Array.isArray(value)) {
        parts.push(`${field}: ${value.join("，")}`);
      } else if (typeof value === "string") {
        parts.push(`${field}: ${value}`);
      }
    }
    if (parts.length) return parts.join("；");
  }
  return fallback;
}

function notifyLoadError(error, fallback) {
  if (isRequestCanceled(error)) {
    return;
  }
  const payload = error?.response?.data;
  const isSchemaOutdated =
    payload &&
    typeof payload === "object" &&
    payload.code === "schema_outdated";
  if (isSchemaOutdated) {
    if (schemaErrorShown.value) return;
    schemaErrorShown.value = true;
  }
  ui.error(getErrorText(error, fallback));
}

onMounted(async () => {
  try {
    await loadCategories();
    applyQueryToState();
    if (ensureDefaultCategory()) {
      await syncRoute();
    }
    await loadArticles();
    if (ensureSelectedChapterArticle()) {
      await syncRoute();
    }
  } finally {
    loadingArticles.value = false;
  }
});

onBeforeUnmount(() => {
  saveCurrentCategoryScrollPosition();
  stopChapterScrollSync();
});

watch(
  () => chapterTocTree.value,
  async (tree) => {
    ensureSelectedChapterArticle();
    chapterTocExpandedIds.value = buildDefaultExpandedIds(tree);
    activeChapterAnchorId.value =
      getSelectedChapterRootNode()?.anchorId || tree[0]?.anchorId || "";
    await nextTick();
    restoreCurrentCategoryScrollPosition();
    startChapterScrollSync();
  },
  { immediate: true },
);

watch(
  () => selectedChapterArticle.value?.id,
  async (id, previousId) => {
    if (!id) return;
    const rootAnchorId = getSelectedChapterRootNode()?.anchorId || "";
    if (rootAnchorId) {
      activeChapterAnchorId.value = rootAnchorId;
    }
    await nextTick();
    if (previousId && id !== previousId) {
      restoreCurrentCategoryScrollPosition();
    }
    startChapterScrollSync();
  },
);

watch(
  () => activeChapterAnchorId.value,
  (anchorId) => {
    if (anchorId && !isCompactViewport()) chapterNavigation.value?.reveal(anchorId);
  },
  { flush: "post" },
);

watch(
  () => [categoryDirectoryTree.value, currentCategory.value?.id],
  () => {
    categoryDirectoryExpandedIds.value = buildDefaultCategoryExpandedIds(
      categoryDirectoryTree.value,
    );
  },
  { immediate: true, deep: true },
);

watch(
  () => route.fullPath,
  async () => {
    if (syncingRoute.value) return;
    saveCurrentCategoryScrollPosition();
    applyQueryToState();
    if (ensureDefaultCategory()) {
      await syncRoute();
    }
    const nextCategoryKey = String(filters.category || "");
    if (
      nextCategoryKey !== loadedCategoryKey.value ||
      (!articles.value.length && !articlesError.value)
    ) {
      await loadArticles();
    }
    if (ensureSelectedChapterArticle()) {
      await syncRoute();
    }
  },
);

watch(
  () => currentCategory.value?.id,
  (value) => {
    if (!value) return;
    if (!createForm.category) {
      createForm.category = value;
    }
  },
  { immediate: true },
);
</script>

<style scoped>
.wiki-layout {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 32px;
}

.wiki-toc {
  min-width: 0;
  align-self: start;
  position: sticky;
  top: 94px;
  padding-right: 18px;
  border-right: 1px solid var(--ui-border);
}

.wiki-head .head-line {
  margin: 8px 0 16px;
  color: var(--ui-text-muted);
  font-size: 17px;
}

.publish-zone {
  margin-bottom: 14px;
}

.collapse-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 0;
  background: transparent;
  color: var(--ui-primary);
  padding: 4px 2px;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.collapse-btn:hover {
  opacity: 0.82;
}

.publish-panel {
  margin-top: 8px;
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-md);
  padding: 12px;
  background: var(--ui-bg);
  box-shadow: var(--shadow-sm);
}

.publish-row {
  display: grid;
  grid-template-columns: 1fr 220px;
  gap: 10px;
  margin-bottom: 8px;
}

.publish-panel .textarea {
  margin-bottom: 8px;
}

.publish-panel :deep(.image-upload-helper) {
  margin-bottom: 6px;
}

.chapter-view {
  margin-top: 10px;
}

.chapter-article-block {
  margin-bottom: 14px;
}

.chapter-article-block:last-child {
  margin-bottom: 0;
}

.chapter-demo-tip {
  margin-top: 10px;
  border: 1px dashed color-mix(in srgb, var(--ui-primary) 36%, transparent);
  border-radius: calc(var(--radius-sm) + 2px);
  background: color-mix(in srgb, var(--ui-primary) 7%, var(--ui-bg-muted));
  color: var(--ui-text-muted);
  padding: 10px 12px;
}

.chapter-view :deep(.article-main) {
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-md);
  padding: 12px 14px;
  background: var(--ui-bg);
  box-shadow: var(--shadow-sm);
}

@media (max-width: 900px) {
  .wiki-layout {
    gap: 14px;
  }

  .wiki-toc {
    padding: 14px;
  }


  .publish-row {
    grid-template-columns: 1fr;
  }

  .article-title {
    font-size: 22px;
  }

  .article-title-row {
    flex-direction: column;
    align-items: flex-start;
  }

  .chapter-view :deep(.article-layout.embedded-mode) {
    border: 1px solid var(--ui-border);
    border-radius: var(--radius-md);
    padding: 12px;
    background: var(--ui-bg);
    box-shadow: var(--shadow-sm);
  }

  .chapter-view :deep(.article-layout.embedded-mode .article-main) {
    border: 0;
    border-radius: 0;
    padding: 0;
    background: transparent;
    box-shadow: none;
  }

  .chapter-view :deep(.article-layout.embedded-mode .side-panel--right) {
    border-top: 1px solid var(--ui-border);
    padding-top: 12px;
  }
}

@media (max-width: 620px) {
  .chapter-view :deep(.article-layout.embedded-mode) {
    padding: 10px;
  }

  .chapter-view :deep(.article-layout.embedded-mode .side-panel--right) {
    padding-top: 10px;
  }
}

@media (max-width: 620px) {
  .wiki-head .head-line {
    font-size: 16px;
  }
}
.wiki-layout {
  gap: clamp(28px, 3vw, 46px);
  align-items: start;
}

.wiki-main {
  min-width: 0;
}

.publish-zone {
  margin-bottom: 22px;
  padding-bottom: 18px;
  border-bottom: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
}

.publish-panel {
  margin-top: 12px;
  border: 0;
  border-top: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
  border-radius: 0;
  padding: 16px 0 0;
  background: transparent;
  box-shadow: none;
}

.chapter-view {
  margin-top: 0;
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.chapter-view.is-loading {
  opacity: 0.56;
  pointer-events: none;
}

.chapter-article-block {
  margin-bottom: 0;
  padding: 28px 0;
  border-top: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
}

.chapter-article-block:first-child {
  padding-top: 0;
  border-top: 0;
}

.chapter-view :deep(.article-layout.embedded-mode) {
  gap: clamp(18px, 2vw, 28px);
}

.chapter-view :deep(.article-main) {
  border: 0;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  padding: 0;
}

.chapter-view :deep(.article-layout.embedded-mode .side-panel--right) {
  border-left: 1px solid color-mix(in srgb, var(--ui-border) 82%, transparent);
  padding-left: 18px;
}

@media (max-width: 900px) {
  .publish-zone {
    margin-bottom: 16px;
    padding-bottom: 14px;
  }

  .wiki-toc {
    padding: 12px;
  }

  .chapter-view :deep(.article-layout.embedded-mode),
  .chapter-view :deep(.article-layout.embedded-mode .article-main) {
    border: 0;
    border-radius: 0;
    background: transparent;
    box-shadow: none;
    padding: 0;
  }

  .chapter-view :deep(.article-layout.embedded-mode .side-panel--right) {
    border-top: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
    border-left: 0;
    padding-left: 0;
    padding-top: 14px;
  }
}

.wiki-layout { max-width: 1512px; margin-inline: auto; }
.wiki-trail { display: flex; align-items: center; gap: 9px; font-size: 14px; color: var(--ui-text-muted); }
.wiki-trail > :first-child { color: var(--ui-primary); }
.wiki-layout .wiki-head { padding: 0; margin: 0 0 18px; border: none; }
@media (min-width: 1201px) {
  .wiki-layout { grid-template-columns: clamp(212px, 17vw, 256px) minmax(0, 1fr); padding-top: 14px; }
}
@media (max-width:1200px) {
  .wiki-layout { grid-template-columns:minmax(0,1fr); }
  .wiki-toc { position:static; }
}
.wiki-layout {max-width:var(--container-width);}
@media(max-width:1200px){
 .wiki-layout {gap:16px;}
 .wiki-layout .wiki-toc {padding:8px 0 14px;border-bottom:1px solid var(--ui-border);border-right:0;}
}
</style>
