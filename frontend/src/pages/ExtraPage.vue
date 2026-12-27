<template>
  <section class="extra-layout">
    <article class="trick-space" v-if="isTricksPanel">
      <template v-if="!detailId">
      <div class="trick-heading">
      <section class="section-contributors-card">
        <ContributorsPanel
          :contributors="trickPageContributors"
          title="本页录入者"
          creator-badge-text="录入者"
          empty-text="当前页面暂无录入者"
        />
      </section>

      <header class="trick-hero trick-hero--single-action">
        <UButton variant="ghost" color="neutral"
          type="button"
          class="trick-hero-action"
          @click="toggleTrickComposer"
        >
          <component :is="auth.isAuthenticated ? (showTrickForm ? X : Plus) : LogIn" :size="16" />
          <span>{{ auth.isAuthenticated ? (showTrickForm ? "收起发布表单" : "提交 Trick") : "登录后提交 Trick" }}</span>
        </UButton>
      </header>

      </div>
      <section
        v-if="auth.isAuthenticated && trickContributionSummary"
        class="trick-contribution-card card"
      >
        <div class="trick-contribution-head">
          <div>
            <p class="trick-contribution-kicker">我的 Trick 贡献值</p>
            <strong class="trick-contribution-score">{{
              trickContributionSummary.score ?? 0
            }}</strong>
          </div>
          <UButton variant="outline" color="neutral" size="sm"
            type="button"
            class="btn btn-mini"
            :disabled="loadingTrickContribution"
            @click="toggleTrickContributionDetails"
          >
            {{
              showTrickContributionDetails ? "收起明细" : "查看贡献值明细"
            }}
          </UButton>
        </div>
        <div class="trick-contribution-meta">
          <span>
            点赞权限：
            {{
              trickContributionSummary.can_like
                ? "已开启"
                : `贡献值达到 ${trickContributionSummary.like_threshold} 后开启`
            }}
          </span>
          <span>
            点踩权限：
            {{
              trickContributionSummary.can_downvote
                ? "已开启"
                : `贡献值达到 ${trickContributionSummary.downvote_threshold} 后开启`
            }}
          </span>
          <span>
            删除审核阈值：{{ trickContributionSummary.delete_review_threshold }} 个点踩
          </span>
        </div>

        <Transition name="trick-form-reveal">
          <div
            v-if="showTrickContributionDetails"
            class="trick-contribution-detail"
          >
            <div
              v-for="item in trickContributionSummary.results || []"
              :key="`trick-contribution-${item.id}`"
              class="trick-contribution-row"
            >
              <div class="trick-contribution-row-main">
                <strong>{{ item.action_label || item.action_type }}</strong>
                <p class="meta">
                  {{ item.trick_title || "未关联 Trick" }} ·
                  {{ formatTime(item.created_at) }}
                </p>
              </div>
              <div class="trick-contribution-row-side">
                <span
                  class="trick-contribution-delta"
                  :class="{
                    'is-positive': Number(item.delta) > 0,
                    'is-negative': Number(item.delta) < 0,
                  }"
                >
                  {{ Number(item.delta) > 0 ? "+" : "" }}{{ item.delta }}
                </span>
                <span class="meta">变动后 {{ item.balance_after }}</span>
                <span v-if="item.is_rollback" class="trick-contribution-rollback"
                  >回滚 / 修正</span
                >
              </div>
            </div>
            <p
              v-if="!(trickContributionSummary.results || []).length"
              class="meta"
            >
              暂无贡献值明细。
            </p>
            <div
              v-if="trickContributionTotalPages > 1"
              class="trick-contribution-pagination"
            >
              <UButton variant="outline" color="neutral" size="sm"
                type="button"
                class="btn btn-mini"
                :disabled="loadingTrickContribution || trickContributionPage <= 1"
                @click="loadTrickContributionPage(trickContributionPage - 1)"
              >
                上一页
              </UButton>
              <span class="meta">
                第 {{ trickContributionPage }} / {{ trickContributionTotalPages }} 页
              </span>
              <UButton variant="outline" color="neutral" size="sm"
                type="button"
                class="btn btn-mini"
                :disabled="
                  loadingTrickContribution ||
                  trickContributionPage >= trickContributionTotalPages
                "
                @click="loadTrickContributionPage(trickContributionPage + 1)"
              >
                下一页
              </UButton>
            </div>
          </div>
        </Transition>
      </section>

      <Transition name="trick-form-reveal">
        <section v-if="showTrickForm" class="trick-submit card trick-submit-panel">
          <div class="trick-submit-head">
            <h4>提交 Trick</h4>
            <div class="trick-submit-head-actions">
              <span class="trick-submit-hint"
                >已选词条 {{ selectedTrickTerms.length }} 个 · 至少选择 1 个</span
              >
              <UButton variant="outline" color="neutral" size="sm"
                type="button"
                class="btn btn-mini trick-collapse-btn"
                @click="showTrickForm = false"
              >
                收起
              </UButton>
            </div>
          </div>
          <UInput variant="none"
            class="field-shell" :ui="{ base: 'input' }"
            v-model="trickForm.title"
            placeholder="标题（必填）"
            required
            aria-label="Trick 标题" />
          <label class="trick-field-stack">
            <span class="trick-field-label">关键词（必填）</span>
            <UInput variant="none"
              class="field-shell" :ui="{ base: 'input' }"
              v-model="trickForm.keywords_text"
              placeholder="使用空格分隔，例如：lowbit 前缀和 位运算"
              required />
          </label>
          <div class="term-picker">
            <div class="term-picker-head">
              <strong>词条</strong>
              <span class="meta">固定分类，支持多选</span>
            </div>
            <UInput variant="none"
              class="field-shell" :ui="{ base: 'input' }"
              v-model="trickTermSearch"
              placeholder="搜索词条（如：数学 / 图论）" />
            <div class="term-options">
              <label
                v-for="term in filteredTrickTerms"
                :key="term.id"
                class="term-option"
              >
                <UCheckbox
                  :model-value="trickForm.term_ids.includes(term.id)"
                  @update:model-value="toggleTrickTerm(term.id)"
                />
                <span>{{ term.name }}</span>
              </label>
            </div>
            <div class="term-selected" v-if="selectedTrickTerms.length">
              <UButton variant="ghost" color="neutral"
                type="button"
                v-for="term in selectedTrickTerms"
                :key="`selected-${term.id}`"
                class="term-chip term-chip-removable"
                @click="removeSelectedTrickTerm(term.id)"
              >
                {{ term.name }} ×
              </UButton>
            </div>
            <p v-else class="meta">当前未选择词条，提交前至少选择 1 个。</p>
          </div>
          <div
            class="trick-editor-shell"
            :class="{ 'is-expanded': submitEditorExpanded }"
          >
            <div class="editor-toolbar">
              <span class="editor-toolbar-label">左侧编写，右侧实时预览</span>
              <UButton variant="outline" color="neutral" size="sm"
                type="button"
                class="btn btn-mini"
                @click="submitEditorExpanded = !submitEditorExpanded"
              >
                {{ submitEditorExpanded ? "收起编写" : "展开编写" }}
              </UButton>
            </div>
            <div class="trick-editor-grid">
              <section class="trick-editor-pane">
                <header class="trick-editor-pane-head">Markdown 原文</header>
                <UTextarea variant="none"
                  class="field-shell" :ui="{ base: 'textarea trick-editor-textarea' }"
                  v-model="trickForm.content_md"
                  placeholder="使用 Markdown 编写 trick 内容" />
              </section>
              <section class="trick-editor-pane">
                <header class="trick-editor-pane-head">渲染预览</header>
                <div
                  class="markdown trick-editor-preview"
                  v-html="renderMarkdown(trickForm.content_md || '')"
                ></div>
              </section>
            </div>
          </div>
          <UButton
            class="btn btn-accent trick-submit-btn"
            :disabled="submittingTrick"
            @click="submitTrick"
          >
            {{ submittingTrick ? "提交中..." : "提交 trick" }}
          </UButton>
        </section>
      </Transition>

      <section class="trick-toolbar">
        <div class="trick-search-field">
          <Search class="trick-search-icon" :size="17" />
          <UInput variant="none"
            class="field-shell" :ui="{ base: 'trick-search-input' }"
            v-model="trickFilters.search"
            placeholder="搜索 trick 标题、关键词或内容"
            aria-label="搜索 trick"
            @keyup.enter="loadTricks(1)" />
          <UButton variant="ghost" color="neutral"
            v-if="trickFilters.search"
            type="button"
            class="trick-search-clear"
            aria-label="清空搜索词"
            @click="clearTrickSearch"
          >
            ×
          </UButton>
          <UButton variant="outline" color="neutral" size="sm"
            type="button"
            class="btn btn-mini trick-search-submit"
            :disabled="trickMeta.loading"
            @click="loadTricks(1)"
          >
            搜索
          </UButton>
        </div>
        <div class="trick-toolbar-actions">
          <div class="trick-term-slot">
          <FieldSelect
            class="select trick-term-filter"
            v-model="trickFilters.termId"
            aria-label="按词条筛选"
            @change="loadTricks(1)"

            :items="[{ label: '全部词条', value: '' }, ...(sortedTrickTerms).map(term => ({ label: (term.name), value: String(term.id) }))]" />
          </div>
          <div class="trick-sort-switch" role="tablist" aria-label="排序方式">
            <UButton variant="ghost" color="neutral"
              type="button"
              role="tab"
              :aria-selected="trickFilters.order === 'likes_desc'"
              class="trick-sort-btn"
              :class="{ 'is-active': trickFilters.order === 'likes_desc' }"
              @click="setTrickOrder('likes_desc')"
            >
              点赞优先
            </UButton>
            <UButton variant="ghost" color="neutral"
              type="button"
              role="tab"
              :aria-selected="trickFilters.order === 'created_newest'"
              class="trick-sort-btn"
              :class="{ 'is-active': trickFilters.order === 'created_newest' }"
              @click="setTrickOrder('created_newest')"
            >
              最新发布
            </UButton>
          </div>
          <UButton variant="outline" color="neutral"
            v-if="auth.isAuthenticated"
            type="button"
            class="btn trick-master-filter-btn"
            :class="{ 'is-active': showMasteredTricks }"
            :disabled="trickMeta.loading"
            @click="toggleShowMasteredTricks"
          >
            {{ showMasteredTricks ? "隐藏已掌握的 trick" : "显示掌握的 trick" }}
          </UButton>
        </div>
      </section>

      <div class="trick-list-meta tabular-nums">
        <span
          >共 {{ trickMeta.count }} 条 · 第 {{ trickMeta.page }} /
          {{ trickTotalPages }} 页 · 每页 {{ TRICK_PAGE_SIZE }} 条</span
        >
        <span
          v-if="hasActiveTrickFilters"
          >{{ showMasteredTricks ? "当前显示已掌握的 trick" : "当前为筛选结果" }}</span
        >
      </div>

      <SkeletonBlock
        v-if="trickMeta.loading && !tricks.length"
        :lines="5"
        :line-height="18"
        label="正在加载 Trick 列表"
      />

      <section
        v-else-if="tricks.length"
        class="trick-grid"
        :class="{ 'is-loading': trickMeta.loading }"
      >
        <article
          v-for="item in tricks"
          :key="item.id"
          class="trick-card"
          @click="openTrick(item)"
        >
            <div class="trick-card-head">
              <div class="trick-card-tags" v-if="item.terms?.length">
              <span
                v-for="term in visibleTrickTerms(item)"
                :key="`card-term-${item.id}-${term.id}`"
                :class="['trick-card-tag', trickTermToneClass(term)]"
              >
                {{ term.name }}
              </span>
              <span
                v-if="hiddenTrickTermCount(item) > 0"
                class="trick-card-tag trick-card-tag--muted"
              >
                +{{ hiddenTrickTermCount(item) }}
              </span>
              </div>
              <span
                class="trick-status-badge trick-status-badge--warning"
                v-if="deleteVoteStatusText(item)"
                >{{ deleteVoteStatusText(item) }}</span
              >
              <span class="trick-status-badge" v-if="showStatus(item)">{{
                statusText(item.status)
              }}</span>
            </div>

          <h5 class="trick-card-heading">
            <UButton variant="ghost" color="neutral"
              type="button"
              class="trick-card-title-btn"
              @click.stop="openTrick(item)"
            >
              <span
                class="trick-card-title"
                v-html="renderInlineMarkdown(item.title || '未命名 trick')"
              ></span>
            </UButton>
          </h5>

          <p v-if="item.content_md" class="trick-excerpt">{{ trickExcerpt(item) }}</p>
          <div class="trick-card-keywords" v-if="item.keywords?.length">
            <span
              v-for="keyword in visibleTrickKeywords(item)"
              :key="`card-keyword-${item.id}-${keyword}`"
              class="trick-keyword-chip"
            >
              {{ keyword }}
            </span>
            <span
              v-if="hiddenTrickKeywordCount(item) > 0"
              class="trick-keyword-chip trick-keyword-chip--muted"
            >
              +{{ hiddenTrickKeywordCount(item) }}
            </span>
          </div>

          <UButton variant="ghost" color="neutral"
            type="button"
            class="trick-card-copy"
            :class="{ 'is-copied': copiedTrickId === item.id }"
            @click.stop="copyTrickMarkdown(item)"
          >
            <Copy :size="14" /> {{ copiedTrickId === item.id ? "✓ 已复制 Markdown" : "一键复制 Markdown" }}
          </UButton>

          <footer class="trick-card-footer">
            <div class="trick-card-author">
              <UserRound :size="15" />
              <span>{{ item.author?.username || "-" }}</span>
            </div>
            <UButton variant="ghost" color="neutral"
              type="button"
              class="trick-card-like"
              :class="{
                'is-liked': Boolean(item.is_liked),
                'is-blocked': Boolean(getTrickLikeBlockedReason(item)),
              }"
              :title="getTrickLikeBlockedReason(item) || (item.is_liked ? '取消点赞' : '点赞')"
              :disabled="isTrickLikeBusy(item.id)"
              @click.stop="toggleTrickLike(item)"
            >
              <Heart :size="15" :fill="item.is_liked ? 'currentColor' : 'none'" />
              <span class="tabular-nums">{{ item.like_count || 0 }}</span>
            </UButton>
          </footer>
        </article>
      </section>

      <EmptyErrorState
        v-if="!trickMeta.loading && !tricks.length"
        title="暂无符合条件的 Trick"
        :description="hasActiveTrickFilters ? '试试调整搜索词、筛选词条或重置过滤条件。' : '当前还没有已收录的 Trick，欢迎贡献第一条内容。'"
        :action-label="hasActiveTrickFilters ? '重置筛选' : ''"
        @action="resetTrickFilters"
      />

      <div
        class="trick-pagination"
        v-if="trickTotalPages > 1"
        aria-label="trick 分页"
      >
        <UButton variant="ghost" color="neutral"
          type="button"
          class="trick-page-nav"
          :disabled="trickMeta.loading || trickMeta.page <= 1"
          @click="loadTrickPage(trickMeta.page - 1)"
        >
          上一页
        </UButton>
        <div class="trick-page-list" role="list" aria-label="页码">
          <template v-for="item in trickPageItems" :key="item.key">
            <span
              v-if="item.type === 'ellipsis'"
              class="trick-page-ellipsis"
              aria-hidden="true"
              >…</span
            >
            <UButton variant="ghost" color="neutral"
              v-else
              type="button"
              class="trick-page-number"
              :class="{ 'is-active': item.page === trickMeta.page }"
              :disabled="trickMeta.loading || item.page === trickMeta.page"
              @click="loadTrickPage(item.page)"
            >
              {{ item.page }}
            </UButton>
          </template>
        </div>
        <UButton variant="ghost" color="neutral"
          type="button"
          class="trick-page-nav"
          :disabled="trickMeta.loading || trickMeta.page >= trickTotalPages"
          @click="loadTrickPage(trickMeta.page + 1)"
        >
          下一页
        </UButton>
      </div>

      </template>
      <section v-else class="trick-reader">
        <button type="button" class="reader-back" @click="returnToTricks">
          <ArrowLeft :size="16" /> 返回技巧列表
        </button>
        <SkeletonBlock v-if="!selectedTrick" :lines="6" label="加载技巧详情" />
        <article v-else>
              <header v-if="selectedTrick.terms?.length || showStatus(selectedTrick)" class="reader-tags">
                  <div class="trick-card-tags" v-if="selectedTrick.terms?.length">
                    <span
                      v-for="term in sortTermItems(selectedTrick.terms)"
                      :key="`modal-term-${selectedTrick.id}-${term.id}`"
                      :class="['trick-card-tag', trickTermToneClass(term)]"
                    >
                      {{ term.name }}
                    </span>
                  </div>
                  <span class="trick-status-badge" v-if="showStatus(selectedTrick)">{{
                    statusText(selectedTrick.status)
                  }}</span>
              </header>

            <div class="trick-reader-body">
              <section class="trick-reader-overview">
                <h1
                  class="trick-reader-title"
                  v-html="renderInlineMarkdown(selectedTrick.title || '未命名 trick')"
                ></h1>

                <div class="trick-reader-meta">
                  <span><UserRound :size="15" aria-hidden="true" /><span class="sr-only">发布者</span>{{ selectedTrick.author?.username || "-" }}</span>
                  <span><Clock3 :size="15" aria-hidden="true" /><time :datetime="selectedTrick.created_at">{{ formatTime(selectedTrick.created_at) }}</time></span>

                  <span v-if="deleteVoteStatusText(selectedTrick)">{{
                    deleteVoteStatusText(selectedTrick)
                  }}</span>
                </div>

                <div
                  class="trick-card-keywords trick-reader-keywords"
                  v-if="selectedTrick.keywords?.length"
                >
                  <span
                    v-for="keyword in selectedTrick.keywords"
                    :key="`modal-keyword-${selectedTrick.id}-${keyword}`"
                    class="trick-keyword-chip"
                  >
                    {{ keyword }}
                  </span>
                </div>

                <div
                  class="trick-action-row trick-reader-manage"
                  v-if="
                    canEditTrick(selectedTrick) ||
                    canDeleteTrick(selectedTrick) ||
                    canModerateTrick(selectedTrick)
                  "
                >
                  <UButton variant="outline" color="neutral" size="sm"
                    class="btn btn-mini"
                    v-if="canEditTrick(selectedTrick)"
                    @click.stop="editingTrickId === selectedTrick.id ? cancelEditTrick() : startEditTrick(selectedTrick)"
                  >
                    {{
                      editingTrickId === selectedTrick.id ? "取消编辑" : "编辑"
                    }}
                  </UButton>
                  <UButton color="error" size="sm"
                    class="btn btn-mini btn-danger"
                    v-if="canDeleteTrick(selectedTrick) && !canResolveDeleteReview(selectedTrick)"
                    @click.stop="deleteTrick(selectedTrick)"
                  >
                    删除
                  </UButton>
                  <UButton variant="outline" color="neutral" size="sm"
                    class="btn btn-mini"
                    v-if="canModerateTrick(selectedTrick)"
                    @click.stop="setTrickStatus(selectedTrick, 'approved')"
                  >
                    通过
                  </UButton>
                  <UButton variant="outline" color="neutral" size="sm"
                    class="btn btn-mini"
                    v-if="canModerateTrick(selectedTrick)"
                    @click.stop="setTrickStatus(selectedTrick, 'rejected')"
                  >
                    拒绝
                  </UButton>
                  <UButton variant="outline" color="neutral" size="sm"
                    class="btn btn-mini"
                    v-if="canResolveDeleteReview(selectedTrick)"
                    @click.stop="resolveTrickDeleteReview(selectedTrick, 'keep')"
                  >
                    保留
                  </UButton>
                  <UButton color="error" size="sm"
                    class="btn btn-mini btn-danger"
                    v-if="canResolveDeleteReview(selectedTrick)"
                    @click.stop="deleteTrick(selectedTrick)"
                  >
                    删除
                  </UButton>
                </div>
              </section>

              <div
                v-if="editingTrickId === selectedTrick.id"
                class="trick-edit-zone trick-reader-editor"
              >
                <p
                  v-if="!auth.isManager && selectedTrick.status === 'approved'"
                  class="meta trick-edit-review-note"
                >
                  该 trick 当前已发布，保存修改后会重新进入待审核状态。
                </p>
                <label class="trick-field-stack">
                  <span class="trick-field-label">标题（必填）</span>
                  <UInput variant="none"
                    class="field-shell" :ui="{ base: 'input' }"
                    v-model="editForm.title"
                    placeholder="用简短语言概括 trick 的核心内容"
                    required />
                </label>
                <label class="trick-field-stack">
                  <span class="trick-field-label">关键词（必填）</span>
                  <UInput variant="none"
                    class="field-shell" :ui="{ base: 'input' }"
                    v-model="editForm.keywords_text"
                    placeholder="使用空格分隔，例如：lowbit 前缀和 位运算"
                    required />
                </label>
                <div class="trick-action-row">
                  <span class="trick-status"
                    >已选词条 {{ editSelectedTrickTerms.length }} 个 · 至少选择
                    1 个</span
                  >
                  <UButton variant="outline" color="neutral" size="sm"
                    class="btn btn-mini"
                    type="button"
                    @click="editTagEditorVisible = !editTagEditorVisible"
                  >
                    {{ editTagEditorVisible ? "收起词条选择" : "编辑词条" }}
                  </UButton>
                </div>
                <div class="term-picker" v-if="editTagEditorVisible">
                  <div class="term-picker-head">
                    <strong>词条</strong>
                    <span class="meta">固定分类，支持多选</span>
                  </div>
                  <UInput variant="none"
                    class="field-shell" :ui="{ base: 'input' }"
                    v-model="editTrickTermSearch"
                    placeholder="搜索词条（如：数学 / 图论）" />
                  <div class="term-options">
                    <label
                      v-for="term in filteredEditTrickTerms"
                      :key="`edit-term-${term.id}`"
                      class="term-option"
                    >
                      <UCheckbox
                        :model-value="editForm.term_ids.includes(term.id)"
                        @update:model-value="toggleEditTrickTerm(term.id)"
                      />
                      <span>{{ term.name }}</span>
                    </label>
                  </div>
                  <div class="term-selected" v-if="editSelectedTrickTerms.length">
                    <UButton variant="ghost" color="neutral"
                      type="button"
                      v-for="term in editSelectedTrickTerms"
                      :key="`edit-selected-${term.id}`"
                      class="term-chip term-chip-removable"
                      @click="removeEditSelectedTrickTerm(term.id)"
                    >
                      {{ term.name }} ×
                    </UButton>
                  </div>
                  <p v-else class="meta">当前未选择词条，保存前至少选择 1 个。</p>
                </div>
                <div
                  class="trick-editor-shell"
                  :class="{ 'is-expanded': editEditorExpanded }"
                >
                  <div class="editor-toolbar">
                    <span class="editor-toolbar-label"
                      >左侧编写，右侧实时预览</span
                    >
                    <UButton variant="outline" color="neutral" size="sm"
                      type="button"
                      class="btn btn-mini"
                      @click="editEditorExpanded = !editEditorExpanded"
                    >
                      {{ editEditorExpanded ? "收起编写" : "展开编写" }}
                    </UButton>
                  </div>
                  <div class="trick-editor-grid">
                    <section class="trick-editor-pane">
                      <header class="trick-editor-pane-head">Markdown 原文</header>
                      <UTextarea variant="none"
                        class="field-shell" :ui="{ base: 'textarea trick-editor-textarea' }"
                        v-model="editForm.content_md" />
                    </section>
                    <section class="trick-editor-pane">
                      <header class="trick-editor-pane-head">渲染预览</header>
                      <div
                        class="markdown trick-editor-preview"
                        v-html="renderMarkdown(editForm.content_md || '')"
                      ></div>
                    </section>
                  </div>
                </div>
                <UButton
                  class="btn btn-accent"
                  :disabled="savingEdit"
                  @click="saveEditTrick(selectedTrick)"
                >
                  {{ savingEdit ? "保存中..." : "保存修改" }}
                </UButton>
              </div>

              <section
                v-else
                ref="detailMarkdownRef"
                class="markdown trick-detail-markdown"
                v-html="renderMarkdown(readerContent)"
              ></section>
            </div>

            <footer class="trick-reader-foot">
              <UButton variant="ghost" color="neutral"
                type="button"
                class="trick-like-pill trick-like-pill--copy"
                :class="{ 'is-copied': copiedTrickId === selectedTrick.id }"
                @click.stop="copyTrickMarkdown(selectedTrick)"
              >
                <component :is="copiedTrickId === selectedTrick.id ? Check : Copy" :size="16" />
                <span>{{ copiedTrickId === selectedTrick.id ? "已复制 Markdown" : "复制 Markdown" }}</span>
              </UButton>
              <UButton variant="ghost" color="neutral"
                v-if="
                  auth.isAuthenticated && selectedTrick.status === 'approved'
                "
                type="button"
                class="trick-like-pill trick-like-pill--mastery"
                :class="{ 'is-mastered': Boolean(selectedTrick.is_mastered) }"
                :disabled="
                  Boolean(selectedTrick.is_mastered) ||
                  isTrickMasteryBusy(selectedTrick.id)
                "
                @click.stop="masterTrick(selectedTrick)"
              >
                <Check :size="16" />
                <span>{{ selectedTrick.is_mastered ? "已掌握" : "掌握" }}</span>
              </UButton>
              <UButton variant="ghost" color="neutral"
                type="button"
                class="trick-like-pill"
                :class="{
                  'is-liked': Boolean(selectedTrick.is_liked),
                  'is-blocked': Boolean(getTrickLikeBlockedReason(selectedTrick)),
                }"
                :aria-pressed="Boolean(selectedTrick.is_liked)"
                :title="getTrickLikeBlockedReason(selectedTrick) || (selectedTrick.is_liked ? '取消点赞' : '点赞')"
                :disabled="isTrickLikeBusy(selectedTrick.id)"
                @click.stop="toggleTrickLike(selectedTrick)"
              >
                <Heart :size="16" :fill="selectedTrick.is_liked ? 'currentColor' : 'none'" />
                <span class="tabular-nums"
                  >{{ selectedTrick.is_liked ? "已点赞" : "点赞" }} ({{
                    selectedTrick.like_count || 0
                  }})</span
                >
              </UButton>
              <UButton variant="ghost" color="neutral"
                type="button"
                class="trick-like-pill trick-like-pill--downvote"
                :class="{
                  'is-downvoted': Boolean(selectedTrick.is_downvoted),
                  'is-blocked': Boolean(getTrickDownvoteBlockedReason(selectedTrick)),
                }"
                :aria-pressed="Boolean(selectedTrick.is_downvoted)"
                :title="getTrickDownvoteBlockedReason(selectedTrick) || (selectedTrick.is_downvoted ? '取消点踩' : '点踩')"
                :disabled="isTrickDownvoteBusy(selectedTrick.id)"
                @click.stop="toggleTrickDownvote(selectedTrick)"
              >
                <ThumbsDown :size="16" :fill="selectedTrick.is_downvoted ? 'currentColor' : 'none'" />
                <span>{{
                  selectedTrick.is_downvoted ? "取消点踩" : "点踩"
                }}</span>
              </UButton>
            </footer>
        </article>
      </section>

      <Teleport to="body">
        <Transition name="aw-modal">
          <div
            v-if="trickDeleteDialogVisible && trickDeleteDialogTarget"
            class="trick-delete-modal"
            role="dialog"
            aria-modal="true"
            aria-label="删除 Trick 确认"
            @click.self="closeTrickDeleteDialog"
          >
            <div
              class="trick-delete-modal-backdrop"
              @click="closeTrickDeleteDialog"
            ></div>
            <article class="trick-delete-modal-card aw-modal-panel card">
              <header class="trick-delete-modal-head">
                <div class="trick-delete-modal-copy">
                  <strong>删除 Trick</strong>
                  <p class="meta">
                    不填写删除说明时，将直接删除；填写后会把说明发送到对应用户通知中。
                  </p>
                </div>
                <UButton variant="ghost" color="neutral"
                  type="button"
                  class="trick-modal-close"
                  aria-label="关闭弹窗"
                  :disabled="deletingTrickId === trickDeleteDialogTarget.id"
                  @click="closeTrickDeleteDialog"
                >
                  ×
                </UButton>
              </header>
              <div class="trick-delete-modal-body">
                <p
                  class="trick-delete-modal-title"
                  v-html="
                    renderInlineMarkdown(
                      trickDeleteDialogTarget.title || '未命名 trick',
                    )
                  "
                ></p>
                <PendingReviewNotePanel
                  v-model="trickDeleteReviewNote"
                  title="删除说明"
                  hint="填写后会随删除通知发送给对应用户"
                  empty-text="可选填写；留空时仅删除，不发送通知。"
                  placeholder="可选填写删除说明；点击删除后会发送到对方的通知栏。"
                />
              </div>
              <footer class="trick-delete-modal-foot">
                <UButton variant="outline" color="neutral"
                  type="button"
                  class="btn"
                  :disabled="deletingTrickId === trickDeleteDialogTarget.id"
                  @click="closeTrickDeleteDialog"
                >
                  取消
                </UButton>
                <UButton color="error"
                  type="button"
                  class="btn btn-danger"
                  :disabled="deletingTrickId === trickDeleteDialogTarget.id"
                  @click="confirmDeleteTrick"
                >
                  {{
                    deletingTrickId === trickDeleteDialogTarget.id
                      ? "删除中..."
                      : "确认删除"
                  }}
                </UButton>
              </footer>
            </article>
          </div>
        </Transition>
      </Teleport>
    </article>

    <div v-else class="extra-docs-layout">
      <aside v-if="isDocsPanel" class="extra-doc-sidebar">
        <ChapterNavigation
          v-model:open="docsOpen"
          title="文档目录"
          :items="docNavigation"
          :active-id="activeDocKey"
          @select="selectDocPage($event.id)"
        />
      </aside>

      <article class="extra-main extra-main--page">
        <header class="extra-head">
          <div class="extra-head-copy">
            <h1 class="page-title" v-html="renderedPageTitle"></h1>
            <p
              v-if="renderedPageDescription"
              class="meta"
              v-html="renderedPageDescription"
            ></p>
          </div>
          <div v-if="canEditPage" class="extra-head-actions">
            <UButton variant="outline" color="neutral" type="button" class="btn" @click="togglePageEditor">
              {{ showPageEditor ? "收起编辑" : "编辑页面" }}
            </UButton>
          </div>
        </header>

        <Transition name="aw-collapse">
          <section v-if="canEditPage && showPageEditor" class="page-editor card">
            <div class="page-editor-grid">
              <UInput variant="none"
                v-model.trim="pageForm.title"
                class="field-shell" :ui="{ base: 'input' }"
                placeholder="页面标题" />
              <UInput variant="none"
                v-model.trim="pageForm.description"
                class="field-shell" :ui="{ base: 'input' }"
                placeholder="页面简介" />
            </div>
            <UTextarea variant="none"
              v-model="pageForm.content_md"
              class="field-shell" :ui="{ base: 'textarea' }"
              placeholder="使用 Markdown 编写页面内容" />
            <div class="trick-action-row">
              <UButton
                type="button"
                class="btn btn-accent"
                :disabled="savingPage"
                @click="savePage"
              >
                {{ savingPage ? "保存中..." : "保存页面" }}
              </UButton>
              <UButton variant="outline" color="neutral"
                type="button"
                class="btn"
                :disabled="savingPage"
                @click="resetPageEditor"
              >
                重置
              </UButton>
            </div>
          </section>
        </Transition>

        <FriendlyLinksPage v-if="isFriendlyLinksDoc" embedded />
        <template v-else>
          <McpDocsPanel v-if="isMcpDoc" />
          <SkeletonBlock
            v-if="pageLoading && !pageExists && !htmlContent"
            :lines="6"
            :line-height="18"
            label="正在加载页面内容"
          />
          <EmptyErrorState
            v-else-if="pageError && !pageExists && !htmlContent"
            tone="error"
            title="页面内容加载失败"
            :description="pageError"
            action-label="重新加载"
            :busy="pageLoading"
            @action="loadPage"
          />
          <section
            v-else
            ref="pageMarkdownRef"
            class="markdown page-markdown"
            v-html="htmlContent"
          ></section>
        </template>
      </article>
    </div>
  </section>
</template>

<script setup>
import { ArrowLeft, Check, Clock3, ThumbsDown, Search, UserRound, Copy, Heart, LogIn, Plus, X, Info, BookOpen, Vote, Megaphone, ShieldCheck, Link2, Plug } from "@lucide/vue";
import ChapterNavigation from "../components/ChapterNavigation.vue";
import {
  computed,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  watch,
} from "vue";
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from "vue-router";

import ContributorsPanel from "../components/ContributorsPanel.vue";
import EmptyErrorState from "../components/EmptyErrorState.vue";
import McpDocsPanel from "../components/McpDocsPanel.vue";
import PendingReviewNotePanel from "../components/review/PendingReviewNotePanel.vue";
import SkeletonBlock from "../components/SkeletonBlock.vue";
import {
  MCP_DOC_DESCRIPTION,
  MCP_DOC_FALLBACK_MARKDOWN,
  MCP_DOC_KEY,
  MCP_DOC_LABEL,
  MCP_DOC_SLUG,
} from "../data/mcpDocs";
import { useDocumentNav } from "../composables/useDocumentNav";
import { useMarkdownCodeCopy } from "../composables/useMarkdownCodeCopy";
import { useOverlayA11y } from "../composables/useOverlayA11y";
import { useRequestControllers } from "../composables/useRequestControllers";
import FriendlyLinksPage from "./FriendlyLinksPage.vue";
import api, { isRequestCanceled } from "../services/api";
import { renderInlineMarkdown, renderMarkdown } from "../services/markdown";
import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { aggregateCreatorContributors } from "../utils/contributors";
import { extractApiError } from "../utils/format";
import { getTrickTermToneClass, sortFixedTrickTerms } from "../utils/trickTerms";

const TRICK_PAGE_SIZE = 20;

const props = defineProps({
  slug: {
    type: String,
    default: "",
  },
});

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const ui = useUiStore();
const { documentNav, loadDocumentNav } = useDocumentNav();

const fallbackDocPages = Object.freeze([
  {
    key: "about",
    slug: "about",
    label: "关于AlgoWiki",
    description: "开源、热爱、互助、友善",
    fallbackContent: "",
  },
  {
    key: "trick-guide",
    slug: "trick-guide",
    label: "trick 规范手册",
    description: "用于说明 trick 技巧条目的提交要求。",
    fallbackContent: "",
  },
  {
    key: "trick-regulation",
    slug: "trick-regulation",
    label: "Trick 页面贡献值与投票规则",
    description: "用于说明 Trick 页面的贡献值、投票权限与审核规则。",
    fallbackContent: "",
  },
  {
    key: "announcement-guide",
    slug: "announcement-guide",
    label: "公告手册",
    description: "用于说明赛事公告的编写范围与发布标准。",
    fallbackContent: "",
  },
  {
    key: "admin-guide",
    slug: "admin-guide",
    label: "管理员手册",
    description: "用于说明审核、管理与日常维护的基本原则。",
    fallbackContent: "",
  },
  {
    key: "friendly-links",
    slug: "friendly-links",
    label: "友链",
    description: "AlgoWiki 相关站点与常用外部资源。",
    fallbackContent: "",
  },
  {
    key: MCP_DOC_KEY,
    slug: MCP_DOC_SLUG,
    label: MCP_DOC_LABEL,
    description: MCP_DOC_DESCRIPTION,
    fallbackContent: MCP_DOC_FALLBACK_MARKDOWN,
  },
]);

const requests = useRequestControllers();
const page = ref(null);
const pageExists = ref(false);
const pageLoading = ref(false);
const pageError = ref("");
const tricks = ref([]);
const trickTerms = ref([]);
const submittingTrick = ref(false);
const savingEdit = ref(false);
const savingPage = ref(false);
const editingTrickId = ref(null);
const showPageEditor = ref(false);
const showTrickForm = ref(false);
const trickTermSearch = ref("");
const editTrickTermSearch = ref("");
const submitEditorExpanded = ref(false);
const editEditorExpanded = ref(false);
const editTagEditorVisible = ref(false);
const trickPageContributors = ref([]);
const trickContributorsLoaded = ref(false);
const selectedTrickId = ref(null);
const detailId = computed(() => normalizePositiveId(route.query.trick));
const readerContent = computed(() => {
  const item = selectedTrick.value;
  const text = item?.content_md || "";
  const heading = text.match(/^\s*#\s+([^\n]+)\n?/);
  return heading && heading[1].trim() === item.title?.trim() ? text.slice(heading[0].length) : text;
});
const copiedTrickId = ref(null);
const detailMarkdownRef = ref(null);
const pageMarkdownRef = ref(null);
const trickLikeBusyIds = ref([]);
const trickDownvoteBusyIds = ref([]);
const trickMasteryBusyIds = ref([]);
const showMasteredTricks = ref(false);
const trickContributionSummary = ref(null);
const trickContributionPage = ref(1);
const loadingTrickContribution = ref(false);
const showTrickContributionDetails = ref(false);
const trickDeleteDialogVisible = ref(false);
const trickDeleteDialogTarget = ref(null);
const trickDeleteReviewNote = ref("");
const deletingTrickId = ref(null);
let trickListRequestId = 0;
let trickSearchDebounceTimer = 0;
let trickCopyBadgeTimer = 0;
let suppressNextTrickSearchWatch = false;
const editOriginalSnapshot = ref("");

const trickForm = reactive({
  title: "",
  content_md: "",
  keywords_text: "",
  term_ids: [],
});

const editForm = reactive({
  title: "",
  content_md: "",
  keywords_text: "",
  term_ids: [],
});

const pageForm = reactive({
  title: "",
  description: "",
  content_md: "",
});

const trickMeta = reactive({
  count: 0,
  page: 1,
  loading: false,
});

const trickFilters = reactive({
  search: "",
  termId: "",
  order: "likes_desc",
});

const hasActiveTrickFilters = computed(() =>
  Boolean(
    trickFilters.search.trim() ||
      trickFilters.termId ||
      trickFilters.order !== "likes_desc" ||
      showMasteredTricks.value,
  ),
);

const currentPageSlug = computed(() => {
  const propSlug = String(props.slug || "")
    .trim()
    .toLowerCase();
  if (propSlug) return propSlug;
  const routeSlug = String(route.params.slug || "")
    .trim()
    .toLowerCase();
  return routeSlug || "about";
});

const isTricksPanel = computed(() => currentPageSlug.value === "tricks");
const isDocsPanel = computed(() => currentPageSlug.value === "about");
const resolvedDocPages = computed(() => {
  const navSource =
    documentNav.value.length > 0
      ? documentNav.value
      : fallbackDocPages.map((item, index) => ({
          id: item.key || `fallback-doc-${index}`,
          title: item.label,
          key: item.key,
          page_slug: item.slug,
          page_title: item.label,
          display_order: (index + 1) * 10,
          is_visible: true,
        }));

  return navSource
    .map((item) => {
      const fallback =
        fallbackDocPages.find(
          (entry) =>
            entry.key === String(item?.key || "").trim() ||
            entry.slug === String(item?.page_slug || item?.slug || "").trim(),
        ) || null;
      const key = String(item?.key || fallback?.key || "").trim().toLowerCase();
      const slug = String(
        item?.page_slug || item?.slug || fallback?.slug || key,
      )
        .trim()
        .toLowerCase();
      if (!key || !slug) return null;
      return {
        key,
        slug,
        label: String(
          item?.title || item?.page_title || fallback?.label || key,
        ).trim(),
        description: String(fallback?.description || "").trim(),
        fallbackContent: fallback?.fallbackContent || "",
      };
    })
    .filter((item) => item?.key && item?.slug);
});
const docsOpen = ref(false);
const docIcons = new Map([
  ["about", Info],
  ["trick-guide", BookOpen],
  ["trick-regulation", Vote],
  ["announcement-guide", Megaphone],
  ["admin-guide", ShieldCheck],
  ["friendly-links", Link2],
  [MCP_DOC_KEY, Plug],
]);
const docNavigation = computed(() => resolvedDocPages.value.map(doc => ({
  id: doc.key,
  text: doc.label,
  depth: 0,
  icon: docIcons.get(doc.key),
})));
const activeDocKey = computed(() => {
  if (!isDocsPanel.value) return currentPageSlug.value;
  const requestedKey = String(route.query.doc || "").trim().toLowerCase();
  const matched = resolvedDocPages.value.find((item) => item.key === requestedKey);
  return matched?.key || resolvedDocPages.value[0]?.key || "about";
});
const activeDoc = computed(
  () =>
    resolvedDocPages.value.find((item) => item.key === activeDocKey.value) ||
    resolvedDocPages.value[0] ||
    fallbackDocPages[0],
);
const pageRequestSlug = computed(() =>
  isDocsPanel.value ? activeDoc.value.slug : currentPageSlug.value,
);
const isFriendlyLinksDoc = computed(
  () => isDocsPanel.value && activeDoc.value.key === "friendly-links",
);
const isMcpDoc = computed(() => pageRequestSlug.value === MCP_DOC_SLUG);
const canEditPage = computed(
  () => !isTricksPanel.value && !isFriendlyLinksDoc.value && auth.isManager,
);
const fallbackPageTitle = computed(() =>
  isDocsPanel.value
    ? activeDoc.value.label
    : titleFromSlug(currentPageSlug.value),
);
const fallbackPageDescription = computed(() =>
  isDocsPanel.value
    ? activeDoc.value.description
    : currentPageSlug.value === "about"
      ? "项目介绍与路线图。"
      : currentPageSlug.value === MCP_DOC_SLUG
        ? MCP_DOC_DESCRIPTION
        : "当前页面暂未填写简介。",
);
const fallbackPageContent = computed(() => {
  if (isDocsPanel.value) return activeDoc.value.fallbackContent;
  if (currentPageSlug.value === MCP_DOC_SLUG) return MCP_DOC_FALLBACK_MARKDOWN;
  return "";
});
const htmlContent = computed(() =>
  renderMarkdown(getEffectivePageContent(page.value)),
);
const trickContributionTotalPages = computed(() => {
  const total = Number(trickContributionSummary.value?.total_pages || 1);
  return Number.isFinite(total) && total > 0 ? total : 1;
});
const trickTotalPages = computed(() => {
  const count = Number(trickMeta.count) || 0;
  return Math.max(1, Math.ceil(count / TRICK_PAGE_SIZE));
});
const trickPageItems = computed(() =>
  buildTrickPageItems(trickMeta.page || 1, trickTotalPages.value),
);
const renderedPageTitle = computed(() =>
  renderInlineMarkdown(
    pageExists.value ? page.value?.title || "" : fallbackPageTitle.value,
  ),
);
const renderedPageDescription = computed(() =>
  renderInlineMarkdown(
    pageExists.value
      ? page.value?.description || ""
      : fallbackPageDescription.value,
  ),
);
const filteredTrickTerms = computed(() => {
  const keyword = trickTermSearch.value.trim().toLowerCase();
  const source = Array.isArray(trickTerms.value) ? trickTerms.value : [];
  if (!keyword) return source;
  return source.filter((item) =>
    String(item.name || "")
      .toLowerCase()
      .includes(keyword),
  );
});
const sortedTrickTerms = computed(() => sortTermItems(trickTerms.value));
const selectedTrickTerms = computed(() => {
  const selected = new Set(trickForm.term_ids);
  return sortTermItems(
    trickTerms.value.filter((term) => selected.has(term.id)),
  );
});
const filteredEditTrickTerms = computed(() => {
  const keyword = editTrickTermSearch.value.trim().toLowerCase();
  const source = Array.isArray(trickTerms.value) ? trickTerms.value : [];
  if (!keyword) return source;
  return source.filter((item) =>
    String(item.name || "")
      .toLowerCase()
      .includes(keyword),
  );
});
const editSelectedTrickTerms = computed(() => {
  const selected = new Set(editForm.term_ids);
  return sortTermItems(
    trickTerms.value.filter((term) => selected.has(term.id)),
  );
});
const selectedTrick = computed(
  () =>
    tricks.value.find((item) => Number(item?.id) === Number(selectedTrickId.value)) ||
    null,
);

function sortTermItems(items) {
  return sortFixedTrickTerms(items);
}

function getEffectivePageContent(item) {
  if (!pageExists.value) return fallbackPageContent.value;
  return item?.content_md || "";
}

function titleFromSlug(slug) {
  if (slug === "about") return "关于 AlgoWiki";
  if (slug === "trick-guide") return "trick 规范手册";
  if (slug === "trick-regulation") return "Trick 页面贡献值与投票规则";
  if (slug === "announcement-guide") return "公告手册";
  if (slug === "admin-guide") return "管理员手册";
  if (slug === MCP_DOC_SLUG) return MCP_DOC_LABEL;
  return String(slug || "新页面")
    .split(/[-_]/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function formatTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")} ${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
}

function statusText(status) {
  const map = {
    pending: "待审核",
    approved: "已通过",
    rejected: "已拒绝",
  };
  return map[status] || status || "-";
}

function deleteVoteStatusText(item) {
  const value = String(item?.delete_vote_review_status || "").trim();
  if (value === "pending") return "删除审核中";
  if (value === "kept" && auth.isManager) return "已审核保留";
  return "";
}

function showStatus(item) {
  return canEditTrick(item) || auth.isManager;
}

function visibleTrickTerms(item, limit = 2) {
  const terms = sortTermItems(item?.terms || []);
  return terms.slice(0, limit);
}

function hiddenTrickTermCount(item, limit = 2) {
  const total = Array.isArray(item?.terms) ? item.terms.length : 0;
  return Math.max(total - limit, 0);
}

function visibleTrickKeywords(item, limit = 4) {
  const keywords = Array.isArray(item?.keywords) ? item.keywords : [];
  return keywords.slice(0, limit);
}

function hiddenTrickKeywordCount(item, limit = 4) {
  const total = Array.isArray(item?.keywords) ? item.keywords.length : 0;
  return Math.max(total - limit, 0);
}

function trickTermToneClass(term) {
  return getTrickTermToneClass(term?.name);
}

async function copyTextToClipboard(text) {
  const normalized = String(text || "");
  if (!normalized) {
    throw new Error("empty");
  }

  if (
    typeof navigator !== "undefined" &&
    navigator.clipboard &&
    typeof navigator.clipboard.writeText === "function"
  ) {
    await navigator.clipboard.writeText(normalized);
    return;
  }

  if (typeof document === "undefined") {
    throw new Error("clipboard_unavailable");
  }

  const textarea = document.createElement("textarea");
  textarea.value = normalized;
  textarea.setAttribute("readonly", "readonly");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  textarea.style.pointerEvents = "none";
  document.body.appendChild(textarea);
  textarea.focus();
  textarea.select();

  try {
    const succeeded = document.execCommand("copy");
    if (!succeeded) {
      throw new Error("copy_failed");
    }
  } finally {
    document.body.removeChild(textarea);
  }
}

function trickExcerpt(item) {
  const text = item.content_md.slice(0, 400)
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/[#*`>]+/g, "").replace(/\s+/g, " ").trim();
  return item.title && text.startsWith(item.title) ? text.slice(item.title.length).trim() : text;
}

async function copyTrickMarkdown(item) {
  const content = String(item?.content_md || "");
  if (!content.trim()) {
    ui.info("该 trick 暂无可复制的 Markdown 内容");
    return;
  }

  try {
    await copyTextToClipboard(content);
    copiedTrickId.value = item.id;
    if (trickCopyBadgeTimer) {
      window.clearTimeout(trickCopyBadgeTimer);
    }
    trickCopyBadgeTimer = window.setTimeout(() => {
      if (copiedTrickId.value === item.id) {
        copiedTrickId.value = null;
      }
      trickCopyBadgeTimer = 0;
    }, 1800);
    ui.success("已复制该 trick 的 Markdown 内容");
  } catch {
    ui.error("复制失败，请稍后重试");
  }
}

function canEditTrick(item) {
  if (!auth.user) return false;
  return auth.isManager || item.author?.id === auth.user.id;
}

function canDeleteTrick(item) {
  return canEditTrick(item);
}

function canModerateTrick(item) {
  return auth.isManager && item.status === "pending";
}

function canResolveDeleteReview(item) {
  return (
    auth.isManager &&
    String(item?.delete_vote_review_status || "").trim() === "pending"
  );
}

function getTrickLikeBlockedReason(item) {
  if (!auth.isAuthenticated) return "登录后可点赞 trick";
  if (item?.is_liked) return "";
  if (item?.author?.id === auth.user?.id) return "不能给自己的 trick 点赞";
  if (item?.status !== "approved") return "仅已通过的 trick 支持点赞";
  if (item?.delete_vote_review_status === "pending") {
    return "该 trick 正在删除审核中，暂不可新增点赞";
  }
  if (!trickContributionSummary.value?.can_like) {
    const threshold = trickContributionSummary.value?.like_threshold || 10;
    return `贡献值达到 ${threshold} 后才可点赞`;
  }
  return "";
}

function getTrickDownvoteBlockedReason(item) {
  if (!auth.isAuthenticated) return "登录后可点踩 trick";
  if (item?.is_downvoted) {
    if (item?.delete_vote_review_status && item?.delete_vote_review_status !== "none") {
      return "该 trick 当前已进入审核流程，暂不可取消点踩";
    }
    return "";
  }
  if (item?.author?.id === auth.user?.id) return "不能给自己的 trick 点踩";
  if (item?.status !== "approved") return "仅已通过的 trick 支持点踩";
  if (item?.delete_vote_review_status && item?.delete_vote_review_status !== "none") {
    return "该 trick 当前不可继续点踩";
  }
  if (!trickContributionSummary.value?.can_downvote) {
    const threshold = trickContributionSummary.value?.downvote_threshold || 10;
    return `贡献值达到 ${threshold} 后才可点踩`;
  }
  return "";
}

function nextPageFromUrl(url, fallback = 2) {
  if (!url) return fallback;
  try {
    return Number(
      new URL(url, window.location.origin).searchParams.get("page") ||
        String(fallback),
    );
  } catch {
    return fallback;
  }
}

function unpackListPayload(data, currentLength = 0) {
  if (Array.isArray(data)) {
    return { results: data, count: currentLength + data.length, next: "" };
  }
  return {
    results: Array.isArray(data?.results) ? data.results : [],
    count: Number.isFinite(data?.count) ? data.count : currentLength,
    next: typeof data?.next === "string" ? data.next : "",
  };
}

function buildTrickPageItems(currentPage, totalPages) {
  const pageCount = Math.max(1, Number(totalPages) || 1);
  const current = Math.min(Math.max(1, Number(currentPage) || 1), pageCount);
  if (pageCount <= 7) {
    return Array.from({ length: pageCount }, (_, index) => ({
      type: "page",
      key: `trick-page-${index + 1}`,
      page: index + 1,
    }));
  }

  const items = [{ type: "page", key: "trick-page-1", page: 1 }];
  const start = Math.max(2, current - 2);
  const end = Math.min(pageCount - 1, current + 2);
  if (start > 2) {
    items.push({ type: "ellipsis", key: `trick-page-ellipsis-left-${current}` });
  }
  for (let page = start; page <= end; page += 1) {
    items.push({
      type: "page",
      key: `trick-page-${page}`,
      page,
    });
  }
  if (end < pageCount - 1) {
    items.push({ type: "ellipsis", key: `trick-page-ellipsis-right-${current}` });
  }
  items.push({
    type: "page",
    key: `trick-page-${pageCount}`,
    page: pageCount,
  });
  return items;
}

function normalizeApiNextPath(nextValue) {
  if (!nextValue) return "";
  try {
    const nextUrl = new URL(String(nextValue), window.location.origin);
    let path = nextUrl.pathname || "";
    if (path.startsWith("/api/")) {
      path = path.slice(4);
    }
    return `${path}${nextUrl.search}`;
  } catch {
    return "";
  }
}

function normalizePositiveId(value) {
  const id = Number.parseInt(String(value || "").trim(), 10);
  return Number.isInteger(id) && id > 0 ? id : null;
}

function isInvalidPageError(error) {
  const payload = error?.response?.data;
  const detail =
    typeof payload?.detail === "string"
      ? payload.detail
      : typeof payload === "string"
        ? payload
        : "";
  return /invalid page|无效页面/i.test(detail);
}

function currentEditSnapshot() {
  return JSON.stringify({
    title: String(editForm.title || ""),
    content_md: String(editForm.content_md || ""),
    keywords_text: String(editForm.keywords_text || ""),
    term_ids: [...editForm.term_ids].sort((a, b) => a - b),
  });
}

function isEditTrickDirty() {
  return Boolean(editingTrickId.value) && currentEditSnapshot() !== editOriginalSnapshot.value;
}

function resetEditTrickState() {
  editingTrickId.value = null;
  editForm.title = "";
  editForm.content_md = "";
  editForm.keywords_text = "";
  editForm.term_ids = [];
  editOriginalSnapshot.value = "";
  editTagEditorVisible.value = false;
  editTrickTermSearch.value = "";
  editEditorExpanded.value = false;
}

async function cancelEditTrick() {
  if (!editingTrickId.value) return true;
  if (isEditTrickDirty()) {
    const confirmed = await ui.confirm({
      title: "放弃未保存修改",
      message: "当前 Trick 编辑内容尚未保存，确定取消编辑吗？",
      confirmText: "放弃修改",
      cancelText: "继续编辑",
      tone: "danger",
    });
    if (!confirmed) return false;
  }
  resetEditTrickState();
  return true;
}

function openTrick(item) {
  router.push({ query: { ...route.query, trick: String(item.id) }, state: { fromTrickList: true } });
}

function returnToTricks() {
  if (window.history.state?.fromTrickList) router.back();
  else syncTrickQuery(null);
}

function closeTrickModal() {
  if (
    selectedTrickId.value &&
    editingTrickId.value &&
    Number(editingTrickId.value) === Number(selectedTrickId.value)
  ) {
    resetEditTrickState();
  }
  closeTrickDeleteDialog();
  if (!showMasteredTricks.value) {
    tricks.value = tricks.value.filter((item) => !item?.is_mastered);
  }
  selectedTrickId.value = null;
  syncTrickQuery(null);
}

async function confirmLeavingTrick(to, from) {
  if (to.path === from.path && to.query.tab === from.query.tab && to.query.trick === from.query.trick) return true;
  if (!selectedTrickId.value || editingTrickId.value !== selectedTrickId.value || !isEditTrickDirty()) return true;
  return await ui.confirm({
    title: "放弃未保存修改",
    message: "离开页面会丢失本次编辑，确定离开吗？",
    confirmText: "放弃并离开",
    cancelText: "继续编辑",
    tone: "danger",
  });
}
onBeforeRouteUpdate(confirmLeavingTrick);
onBeforeRouteLeave(confirmLeavingTrick);

function syncTrickQuery(trickId) {
  if (!isTricksPanel.value) return;
  const nextQuery = { ...route.query };
  const normalizedId = normalizePositiveId(trickId);
  if (normalizedId) nextQuery.trick = String(normalizedId);
  else delete nextQuery.trick;
  if (String(route.query.trick || "") === String(nextQuery.trick || "")) return;
  router.replace({ name: route.name || "competitions", params: route.params, query: nextQuery }).catch(() => {});
}

async function applyRouteTrickQuery(rawTrickId) {
  if (!isTricksPanel.value) return;
  const trickId = normalizePositiveId(rawTrickId);
  if (!trickId) {
    if (selectedTrickId.value) closeTrickModal();
    return;
  }
  if (tricks.value.some((item) => Number(item.id) === trickId)) {
    selectedTrickId.value = trickId;
    return;
  }
  try {
    const { data } = await api.get(`/tricks/${trickId}/`);
    if (detailId.value !== trickId) return;
    if (!data?.id) return syncTrickQuery(null);
    tricks.value = [data, ...tricks.value.filter((item) => Number(item.id) !== Number(data.id))];
    selectedTrickId.value = Number(data.id);
  } catch (error) {
    if (detailId.value !== trickId) return;
    syncTrickQuery(null);
    selectedTrickId.value = null;
    ui.error(getErrorText(error, "目标 trick 暂时不可查看"));
  }
}

function openTrickDeleteDialog(item) {
  trickDeleteDialogTarget.value = item;
  trickDeleteReviewNote.value = "";
  trickDeleteDialogVisible.value = true;
}

function closeTrickDeleteDialog() {
  if (
    trickDeleteDialogTarget.value &&
    deletingTrickId.value &&
    Number(deletingTrickId.value) === Number(trickDeleteDialogTarget.value.id)
  ) {
    return;
  }
  trickDeleteDialogVisible.value = false;
  trickDeleteDialogTarget.value = null;
  trickDeleteReviewNote.value = "";
}

function toggleTrickComposer() {
  if (showTrickForm.value) {
    showTrickForm.value = false;
    return;
  }
  if (!auth.isAuthenticated) {
    router.push({ name: "auth", query: { redirect: route.fullPath } });
    return;
  }
  showTrickForm.value = true;
}

function clearTrickSearch() {
  suppressNextTrickSearchWatch = true;
  trickFilters.search = "";
  loadTricks(1);
}

function setTrickOrder(order) {
  const value = String(order || "").trim();
  if (!value || value === trickFilters.order) return;
  trickFilters.order = value;
  loadTricks(1);
}

function isTrickLikeBusy(trickId) {
  return trickLikeBusyIds.value.includes(Number(trickId));
}

function isTrickDownvoteBusy(trickId) {
  return trickDownvoteBusyIds.value.includes(Number(trickId));
}

function isTrickMasteryBusy(trickId) {
  return trickMasteryBusyIds.value.includes(Number(trickId));
}

function syncTrickRecord(record) {
  if (!record?.id) return;
  tricks.value = tricks.value.map((item) =>
    Number(item.id) === Number(record.id) ? { ...item, ...record } : item,
  );
}

async function masterTrick(item) {
  const trickId = Number(item?.id);
  if (!Number.isFinite(trickId)) return;
  if (!auth.isAuthenticated) {
    ui.info("登录后可标记已掌握");
    return;
  }
  if (item?.is_mastered || isTrickMasteryBusy(trickId)) return;

  trickMasteryBusyIds.value = [...trickMasteryBusyIds.value, trickId];
  try {
    const { data } = await api.post(`/tricks/${trickId}/master/`, {});
    syncTrickRecord(data);
    ui.success("已标记为掌握");
    if (!showMasteredTricks.value) {
      closeTrickModal();
      await loadTricks(1);
    }
  } catch (error) {
    ui.error(getErrorText(error, "标记掌握失败"));
  } finally {
    trickMasteryBusyIds.value = trickMasteryBusyIds.value.filter(
      (value) => value !== trickId,
    );
  }
}

async function toggleTrickLike(item) {
  const trickId = Number(item?.id);
  if (!Number.isFinite(trickId)) return;
  const blockedReason = getTrickLikeBlockedReason(item);
  if (blockedReason) {
    ui.info(blockedReason);
    return;
  }
  if (isTrickLikeBusy(trickId)) return;

  trickLikeBusyIds.value = [...trickLikeBusyIds.value, trickId];
  try {
    const action = item?.is_liked ? "unlike" : "like";
    const { data } = await api.post(`/tricks/${trickId}/${action}/`, {});
    syncTrickRecord(data);
  } catch (error) {
    ui.error(getErrorText(error, "点赞操作失败"));
  } finally {
    trickLikeBusyIds.value = trickLikeBusyIds.value.filter(
      (value) => value !== trickId,
    );
  }
}

async function toggleTrickDownvote(item) {
  const trickId = Number(item?.id);
  if (!Number.isFinite(trickId)) return;
  const blockedReason = getTrickDownvoteBlockedReason(item);
  if (blockedReason) {
    ui.info(blockedReason);
    return;
  }
  if (isTrickDownvoteBusy(trickId)) return;
  trickDownvoteBusyIds.value = [...trickDownvoteBusyIds.value, trickId];
  try {
    const action = item?.is_downvoted ? "undownvote" : "downvote";
    const { data } = await api.post(`/tricks/${trickId}/${action}/`, {});
    syncTrickRecord(data);
    await loadTrickContribution(trickContributionPage.value);
    if (action === "undownvote") {
      ui.success("已取消点踩");
    } else if (data?.delete_vote_review_status === "pending") {
      ui.success("该 trick 已达到点踩阈值，现已进入删除审核。");
    } else {
      ui.success("已点踩该 trick");
    }
  } catch (error) {
    ui.error(getErrorText(error, item?.is_downvoted ? "取消点踩失败" : "点踩失败"));
  } finally {
    trickDownvoteBusyIds.value = trickDownvoteBusyIds.value.filter(
      (value) => value !== trickId,
    );
  }
}

function getErrorText(error, fallback = "操作失败") {
  const payload = error?.response?.data;
  if (!payload) return fallback;
  if (typeof payload === "string") return payload;
  if (typeof payload.detail === "string") return payload.detail;
  return fallback;
}

function applyPageToForm(item) {
  pageForm.title = item?.title || fallbackPageTitle.value;
  pageForm.description = item?.description || fallbackPageDescription.value;
  pageForm.content_md = getEffectivePageContent(item);
}

function selectDocPage(key) {
  docsOpen.value = false;
  if (!isDocsPanel.value) return;
  const targetKey = String(key || "").trim().toLowerCase();
  if (!resolvedDocPages.value.some((item) => item.key === targetKey)) return;
  const nextQuery = { ...route.query };
  if (targetKey === "about") {
    delete nextQuery.doc;
  } else {
    nextQuery.doc = targetKey;
  }
  router.replace({
    name: String(route.name || "extra"),
    params: route.params,
    query: nextQuery,
  });
}

async function loadPage() {
  if (isTricksPanel.value) return;
  const controller = requests.replace("extra-page");
  page.value = null;
  pageExists.value = false;
  pageError.value = "";
  pageLoading.value = true;
  trickPageContributors.value = [];
  try {
    const { data } = await api.get(`/pages/${pageRequestSlug.value}/`, {
      signal: controller.signal,
    });
    if (!requests.isCurrent("extra-page", controller)) return;
    page.value = data;
    pageExists.value = true;
    applyPageToForm(data);
  } catch (error) {
    if (isRequestCanceled(error) || !requests.isCurrent("extra-page", controller)) return;
    page.value = null;
    applyPageToForm(null);
    if (error?.response?.status !== 404) {
      pageError.value = extractApiError(error, "页面加载失败，请稍后重试");
      ui.error(pageError.value);
    }
  } finally {
    if (requests.release("extra-page", controller)) {
      pageLoading.value = false;
    }
  }
}

function resetPageEditor() {
  applyPageToForm(page.value);
}

function togglePageEditor() {
  showPageEditor.value = !showPageEditor.value;
  if (showPageEditor.value) {
    resetPageEditor();
  }
}

async function savePage() {
  if (!canEditPage.value) return;
  const title = String(pageForm.title || "").trim();
  if (!title) {
    ui.info("请填写页面标题");
    return;
  }

  savingPage.value = true;
  try {
    let data;
    const payload = {
      title,
      description: String(pageForm.description || "").trim(),
      content_md: pageForm.content_md || "",
      access_level: "public",
      is_enabled: true,
    };

    if (pageExists.value) {
      ({ data } = await api.patch(`/pages/${pageRequestSlug.value}/`, payload));
    } else {
      ({ data } = await api.post("/pages/", {
        ...payload,
        slug: pageRequestSlug.value,
      }));
      pageExists.value = true;
    }

    page.value = data;
    applyPageToForm(data);
    showPageEditor.value = false;
    ui.success("页面已更新");
  } catch (error) {
    ui.error(getErrorText(error, "页面保存失败"));
  } finally {
    savingPage.value = false;
  }
}

function buildTrickListParams(pageNo = 1) {
  const params = {
    page: pageNo,
    page_size: TRICK_PAGE_SIZE,
    order: trickFilters.order || "likes_desc",
  };
  if (trickFilters.search.trim()) params.search = trickFilters.search.trim();
  if (trickFilters.termId) params.term = trickFilters.termId;
  if (showMasteredTricks.value && auth.isAuthenticated) {
    params.include_mastered = "1";
  }
  return params;
}

function buildTrickContributorQuery() {
  return "/tricks/?page_size=200&order=created_newest&include_mastered=1";
}

async function loadTrickPageContributors(force = false) {
  if (trickContributorsLoaded.value && !force) return;
  const rows = [];
  let nextPath = buildTrickContributorQuery();

  try {
    while (nextPath) {
      const { data } = await api.get(nextPath);
      const parsed = unpackListPayload(data, rows.length);
      rows.push(...parsed.results);
      nextPath = normalizeApiNextPath(parsed.next);
    }
    trickPageContributors.value = aggregateCreatorContributors(rows, {
      userKey: "author",
    });
    trickContributorsLoaded.value = true;
  } catch {
    trickPageContributors.value = [];
  }
}

async function loadTricks(pageNo = 1) {
  if (trickSearchDebounceTimer) {
    window.clearTimeout(trickSearchDebounceTimer);
    trickSearchDebounceTimer = 0;
  }
  const requestId = ++trickListRequestId;
  const targetPage = Math.max(
    1,
    Math.min(Math.floor(Number(pageNo) || 1), trickTotalPages.value || 1),
  );
  trickMeta.loading = true;
  try {
    const params = buildTrickListParams(targetPage);
    const { data } = await api.get("/tricks/", { params });
    if (requestId !== trickListRequestId) return;
    const parsed = unpackListPayload(data, tricks.value.length);
    tricks.value = parsed.results;
    trickMeta.count = parsed.count;
    trickMeta.page = targetPage;
    if (
      selectedTrickId.value &&
      !tricks.value.some((item) => Number(item.id) === Number(selectedTrickId.value))
    ) {
      selectedTrickId.value = null;
    }
    if (targetPage === 1 && !trickContributorsLoaded.value) {
      await loadTrickPageContributors();
    }
  } catch (error) {
    if (requestId !== trickListRequestId) return;
    if (targetPage > 1 && isInvalidPageError(error)) {
      ui.info("当前页已失效，已返回第一页");
      await loadTricks(1);
      return;
    }
    ui.error(getErrorText(error, "trick 列表加载失败"));
  } finally {
    if (requestId === trickListRequestId) {
      trickMeta.loading = false;
    }
  }
}

async function loadTrickTerms() {
  const all = [];
  let nextPath = "/trick-terms/?page_size=200";

  try {
    while (nextPath) {
      const { data } = await api.get(nextPath);
      const parsed = unpackListPayload(data, all.length);
      all.push(...parsed.results);
      nextPath = normalizeApiNextPath(parsed.next);
    }
    trickTerms.value = sortTermItems(all);
  } catch (error) {
    trickTerms.value = sortTermItems(all);
    ui.error(getErrorText(error, "词条列表加载失败"));
  }
}

function toggleTrickTerm(termId) {
  const value = Number(termId);
  if (!Number.isFinite(value)) return;
  if (trickForm.term_ids.includes(value)) {
    trickForm.term_ids = trickForm.term_ids.filter((id) => id !== value);
  } else {
    trickForm.term_ids = [...trickForm.term_ids, value];
  }
}

function removeSelectedTrickTerm(termId) {
  const value = Number(termId);
  if (!Number.isFinite(value)) return;
  trickForm.term_ids = trickForm.term_ids.filter((id) => id !== value);
}

function resetTrickFilters() {
  suppressNextTrickSearchWatch = true;
  trickFilters.search = "";
  trickFilters.termId = "";
  trickFilters.order = "likes_desc";
  showMasteredTricks.value = false;
  loadTricks(1);
}

function toggleShowMasteredTricks() {
  if (!auth.isAuthenticated) return;
  showMasteredTricks.value = !showMasteredTricks.value;
  closeTrickModal();
  loadTricks(1);
}

function toggleEditTrickTerm(termId) {
  const value = Number(termId);
  if (!Number.isFinite(value)) return;
  if (editForm.term_ids.includes(value)) {
    editForm.term_ids = editForm.term_ids.filter((id) => id !== value);
  } else {
    editForm.term_ids = [...editForm.term_ids, value];
  }
}

function removeEditSelectedTrickTerm(termId) {
  const value = Number(termId);
  if (!Number.isFinite(value)) return;
  editForm.term_ids = editForm.term_ids.filter((id) => id !== value);
}

function loadTrickPage(pageNo) {
  const targetPage = Math.max(
    1,
    Math.min(Math.floor(Number(pageNo) || 1), trickTotalPages.value),
  );
  if (targetPage === trickMeta.page || trickMeta.loading) return;
  loadTricks(targetPage);
}

function startEditTrick(item) {
  if (editingTrickId.value === item.id) {
    cancelEditTrick();
    return;
  }
  editingTrickId.value = item.id;
  editForm.title = item.title || "";
  editForm.content_md = item.content_md || "";
  editForm.keywords_text = item.keywords_text || "";
  editForm.term_ids = Array.isArray(item.terms)
    ? item.terms
        .map((term) => Number(term.id))
        .filter((id) => Number.isFinite(id))
    : [];
  editOriginalSnapshot.value = currentEditSnapshot();
  editTagEditorVisible.value = false;
  editTrickTermSearch.value = "";
}

async function saveEditTrick(item) {
  if (!canEditTrick(item)) return;
  const title = String(editForm.title || "").trim();
  const content = editForm.content_md.trim();
  const keywords = String(editForm.keywords_text || "").trim();
  if (!title) {
    ui.info("请填写标题");
    return;
  }
  if (!content) {
    ui.info("内容不能为空");
    return;
  }
  if (!keywords) {
    ui.info("请填写关键词");
    return;
  }
  if (!editForm.term_ids.length) {
    ui.info("请至少选择一个词条");
    return;
  }
  if (savingEdit.value) return;

  savingEdit.value = true;
  try {
    await api.patch(`/tricks/${item.id}/`, {
      title,
      content_md: content,
      keywords_text: keywords,
      term_ids: editForm.term_ids,
    });
    resetEditTrickState();
    trickContributorsLoaded.value = false;
    ui.success(auth.isManager ? "已更新 trick" : "已提交修改，等待审核");
    await loadTricks(1);
  } catch (error) {
    ui.error(getErrorText(error, "保存失败"));
  } finally {
    savingEdit.value = false;
  }
}

async function deleteTrick(item) {
  if (!canDeleteTrick(item)) return;
  if (auth.isManager) {
    openTrickDeleteDialog(item);
    return;
  }
  const confirmed = await ui.confirm({
    title: "删除 Trick",
    message: `确认删除“${item?.title || "该 trick"}”吗？此操作不可撤销。`,
    confirmText: "确认删除",
    cancelText: "保留",
    tone: "danger",
  });
  if (!confirmed) return;
  await performDeleteTrick(item);
}

async function confirmDeleteTrick() {
  if (!trickDeleteDialogTarget.value) return;
  await performDeleteTrick(trickDeleteDialogTarget.value, {
    review_note: trickDeleteReviewNote.value,
  });
}

async function performDeleteTrick(item, payload = {}) {
  try {
    deletingTrickId.value = item.id;
    const reviewNote = String(payload?.review_note || "").trim();
    await api.delete(`/tricks/${item.id}/`, {
      data: {
        review_note: reviewNote,
      },
    });
    ui.success(reviewNote ? "已删除并通知作者" : "已删除");
    deletingTrickId.value = null;
    if (editingTrickId.value === item.id) {
      resetEditTrickState();
    }
    if (selectedTrickId.value === item.id) {
      closeTrickModal();
    }
    closeTrickDeleteDialog();
    trickContributorsLoaded.value = false;
    await loadTricks(1);
  } catch (error) {
    ui.error(getErrorText(error, "删除失败"));
  } finally {
    deletingTrickId.value = null;
  }
}

async function loadTrickContribution(pageNo = trickContributionPage.value) {
  if (!auth.isAuthenticated) {
    trickContributionSummary.value = null;
    trickContributionPage.value = 1;
    showTrickContributionDetails.value = false;
    return;
  }
  loadingTrickContribution.value = true;
  try {
    const page = Math.max(1, Number(pageNo) || 1);
    const { data } = await api.get("/me/trick-contribution/", {
      params: { page },
    });
    trickContributionPage.value = Number(data?.page || page);
    trickContributionSummary.value = data;
  } catch (error) {
    trickContributionSummary.value = null;
    trickContributionPage.value = 1;
    ui.error(getErrorText(error, "Trick 贡献值加载失败"));
  } finally {
    loadingTrickContribution.value = false;
  }
}

function loadTrickContributionPage(pageNo) {
  const nextPage = Math.max(
    1,
    Math.min(Number(pageNo) || 1, trickContributionTotalPages.value),
  );
  return loadTrickContribution(nextPage);
}

function toggleTrickContributionDetails() {
  if (!trickContributionSummary.value) return;
  showTrickContributionDetails.value = !showTrickContributionDetails.value;
  if (showTrickContributionDetails.value && trickContributionPage.value !== 1) {
    loadTrickContribution(1);
  }
}

async function setTrickStatus(item, status) {
  if (!canModerateTrick(item)) return;
  try {
    await api.post(`/tricks/${item.id}/set-status/`, { status });
    ui.success(status === "approved" ? "已通过审核" : "已拒绝");
    if (status === "approved") {
      trickContributorsLoaded.value = false;
      await loadTrickContribution();
    }
    await loadTricks(1);
  } catch (error) {
    ui.error(getErrorText(error, "审核操作失败"));
  }
}

async function resolveTrickDeleteReview(item, action) {
  if (!canResolveDeleteReview(item)) return;
  try {
    const { data } = await api.post(`/tricks/${item.id}/resolve-delete-review/`, {
      action,
      review_note: "",
    });
    syncTrickRecord(data);
    ui.success(action === "keep" ? "已保留该 trick" : "已完成删除审核");
    await loadTricks(1);
  } catch (error) {
    ui.error(getErrorText(error, "删除审核处理失败"));
  }
}

async function submitTrick() {
  if (!auth.isAuthenticated) {
    ui.info("请先登录后再提交 trick");
    return;
  }
  if (submittingTrick.value) return;

  const title = String(trickForm.title || "").trim();
  const content = trickForm.content_md.trim();
  const keywords = String(trickForm.keywords_text || "").trim();
  if (!title) {
    ui.info("请填写标题");
    return;
  }
  if (!keywords) {
    ui.info("请填写关键词");
    return;
  }
  if (!content) {
    ui.info("请填写 Markdown 内容");
    return;
  }
  if (!trickForm.term_ids.length) {
    ui.info("请至少选择一个词条");
    return;
  }

  submittingTrick.value = true;
  try {
    const { data } = await api.post("/tricks/", {
      title,
      content_md: content,
      keywords_text: keywords,
      term_ids: trickForm.term_ids,
    });
    trickForm.title = "";
    trickForm.content_md = "";
    trickForm.keywords_text = "";
    trickForm.term_ids = [];
    if (data?.status === "pending") {
      ui.success("trick 提交成功，等待审核");
    } else {
      ui.success("trick 已发布");
    }
    showTrickForm.value = false;
    trickContributorsLoaded.value = false;
    await loadTricks(1);
    await loadTrickTerms();
  } catch (error) {
    ui.error(getErrorText(error, "trick 提交失败"));
  } finally {
    submittingTrick.value = false;
  }
}

watch(
  () => [currentPageSlug.value, pageRequestSlug.value],
  async () => {
    showPageEditor.value = false;
    showTrickForm.value = false;
    selectedTrickId.value = null;
    showMasteredTricks.value = false;
    showTrickContributionDetails.value = false;
    suppressNextTrickSearchWatch = true;
    trickFilters.search = "";
    trickFilters.termId = "";
    trickFilters.order = "likes_desc";
    trickContributorsLoaded.value = false;
    resetEditTrickState();
    if (isTricksPanel.value) {
      await Promise.all([
        loadTrickTerms(),
        loadTricks(1),
        loadTrickContribution(),
      ]);
      await applyRouteTrickQuery(route.query.trick);
      return;
    }
    trickContributionSummary.value = null;
    if (isDocsPanel.value) {
      await loadDocumentNav();
    }
    await loadPage();
  },
  { immediate: true },
);

watch(
  () => trickFilters.search,
  () => {
    if (!isTricksPanel.value) return;
    if (suppressNextTrickSearchWatch) {
      suppressNextTrickSearchWatch = false;
      return;
    }
    if (trickSearchDebounceTimer) {
      window.clearTimeout(trickSearchDebounceTimer);
    }
    trickSearchDebounceTimer = window.setTimeout(() => {
      trickSearchDebounceTimer = 0;
      loadTricks(1);
    }, 300);
  },
);

watch(
  () => route.query.trick,
  async (value) => {
    await applyRouteTrickQuery(value);
  },
);

useOverlayA11y(
  () => Boolean(trickDeleteDialogVisible.value && trickDeleteDialogTarget.value),
  closeTrickDeleteDialog,
);

useMarkdownCodeCopy(
  detailMarkdownRef,
  () => `${selectedTrick.value?.id || ""}:${selectedTrick.value?.content_md || ""}:${editingTrickId.value || ""}`,
);

useMarkdownCodeCopy(pageMarkdownRef, htmlContent);

watch(selectedTrick, (item) => {
  if (!item && selectedTrickId.value) {
    selectedTrickId.value = null;
  }
});

watch(
  () => auth.isAuthenticated,
  async (value) => {
    if (!isTricksPanel.value) return;
    if (!value) {
      trickContributionSummary.value = null;
      showTrickContributionDetails.value = false;
      showMasteredTricks.value = false;
      await loadTricks(1);
    } else {
      await Promise.all([loadTrickContribution(), loadTricks(1)]);
    }
    await applyRouteTrickQuery(route.query.trick);
  },
);

onMounted(async () => {
  const handleFocus = async () => {
    if (!isTricksPanel.value) return;
    await Promise.all([loadTrickTerms(), loadTrickContribution()]);
  };
  const handleKeydown = (event) => {
    if (event.key === "Escape" && !trickDeleteDialogVisible.value) editEditorExpanded.value = false;
    if (
      event.key === "Escape" &&
      submitEditorExpanded.value &&
      !selectedTrickId.value &&
      !trickDeleteDialogVisible.value
    ) {
      submitEditorExpanded.value = false;
    }
  };

  window.addEventListener("focus", handleFocus);
  window.addEventListener("keydown", handleKeydown);
  onBeforeUnmount(() => {
    window.removeEventListener("focus", handleFocus);
    window.removeEventListener("keydown", handleKeydown);
    if (trickSearchDebounceTimer) {
      window.clearTimeout(trickSearchDebounceTimer);
      trickSearchDebounceTimer = 0;
    }
    if (trickCopyBadgeTimer) {
      window.clearTimeout(trickCopyBadgeTimer);
      trickCopyBadgeTimer = 0;
    }
  });
});
</script>

<style scoped>
.extra-layout {
  display: block;
}

.extra-docs-layout {
  display:grid;
  max-width:var(--site-width);
  margin:auto;
  padding:18px 24px;
  gap:clamp(30px,4vw,68px);
  align-items:start;
}
.extra-docs-layout:has(.extra-doc-sidebar) {
  grid-template-columns:270px minmax(0,1fr);
}
.extra-doc-sidebar {
  position:sticky;
  top:94px;
  padding-right:18px;
  border-right:1px solid var(--ui-border);
}
.extra-main--page {
  display:grid;
  grid-template-columns:minmax(0,1fr);
  gap:14px;
  max-width:860px;
  min-width:0;
}
.page-title {
  margin:0;
  font:700 clamp(26px,2.5vw,36px)/1.3 var(--font-display);
  letter-spacing:-.025em;
  overflow-wrap:anywhere;
}
.extra-head-copy .meta {
  margin:10px 0 0;
  font-size:16px;
  line-height:1.7;
}
.extra-main .extra-head {
  padding-bottom:22px;
  border-bottom:1px solid var(--ui-border);
}
@media(max-width:1200px) {
  .extra-docs-layout, .extra-docs-layout:has(.extra-doc-sidebar) {
    padding:6px 0;
    grid-template-columns:minmax(0,1fr);
    gap:24px;
    max-width:860px;
  }
  .extra-doc-sidebar {position:static;border:0;padding:0;}
}
.extra-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}

.extra-head-copy {
  min-width: 0;
}

.extra-head-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.page-editor {
  padding: 14px;
  display: grid;
  gap: 10px;
}

.page-editor-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.page-markdown {
  min-width: 0;
}

.page-markdown :deep(img) {
  max-width: 100%;
  height: auto;
  border-radius: var(--radius-lg);
}

.trick-space {
  display: grid;
  gap: 16px;
}

.trick-hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
}

.trick-hero--single-action {
  justify-content: flex-end;
}

.trick-hero-copy {
  min-width: 0;
}

.trick-hero-meta {
  margin-top: 6px;
  max-width: 760px;
}

.trick-hero-action {
  border: none;
  border-radius: 999px;
  background: var(--accent-gradient);
  color: var(--ui-text-inverted, #fff);
  padding: 14px 22px;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 700;
  cursor: pointer;
  box-shadow: var(--shadow-sm);
  transition:
    transform var(--dur-fast, 150ms) var(--ease-out, ease),
    box-shadow var(--dur-fast, 150ms) var(--ease-standard, ease),
    filter var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.trick-hero-action:hover {
  transform: translateY(-1px);
  box-shadow: 0 16px 34px rgba(11, 132, 255, 0.24);
  filter: saturate(1.05);
}

.trick-contribution-card {
  display: grid;
  gap: 12px;
  padding: 18px 20px;
  border-radius: var(--radius-2xl);
}

.trick-contribution-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.trick-contribution-kicker {
  margin: 0 0 6px;
  color: var(--ui-text-muted);
  font-size: 13px;
  font-weight: 700;
}

.trick-contribution-score {
  font-size: clamp(28px, 3vw, 40px);
  line-height: 1;
  color: var(--ui-text-highlighted);
}

.trick-contribution-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 18px;
  color: var(--ui-text-muted);
  font-size: 13px;
}

.trick-contribution-detail {
  display: grid;
  gap: 10px;
}

.trick-contribution-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border-radius: var(--radius-xl);
  border: 1px solid color-mix(in srgb, var(--ui-border) 88%, transparent);
  background: color-mix(in srgb, var(--ui-bg-muted) 90%, white 10%);
}

.trick-contribution-row-main {
  min-width: 0;
  display: grid;
  gap: 4px;
}

.trick-contribution-row-side {
  flex: 0 0 auto;
  display: grid;
  justify-items: end;
  gap: 4px;
}

.trick-contribution-delta {
  font-size: 18px;
  font-weight: 800;
  color: var(--ui-text-highlighted);
}

.trick-contribution-delta.is-positive {
  color: color-mix(in srgb, var(--ui-success, #16a34a) 84%, var(--ui-text-highlighted));
}

.trick-contribution-delta.is-negative {
  color: color-mix(in srgb, var(--ui-error, #dc2626) 84%, var(--ui-text-highlighted));
}

.trick-contribution-rollback {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 3px 8px;
  font-size: 11px;
  font-weight: 700;
  color: color-mix(in srgb, #d97706 82%, var(--ui-text-highlighted));
  background: color-mix(in srgb, #f59e0b 16%, var(--ui-bg));
}

.trick-contribution-pagination {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  padding-top: 2px;
}

.trick-submit-panel {
  margin-top: -2px;
}

.trick-toolbar {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
  padding: 10px 14px;
  border: 1px solid color-mix(in srgb, var(--ui-border) 88%, transparent);
  border-radius: var(--radius-2xl);
  background: var(--ui-bg);
  box-shadow: var(--shadow-sm);
}

.trick-search-field {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 2px;
}

.trick-search-clear {
  flex: 0 0 auto;
  width: 24px;
  height: 24px;
  border: 0;
  border-radius: 999px;
  background: color-mix(in srgb, var(--ui-text-muted) 14%, transparent);
  color: var(--ui-text-muted);
  font-size: 16px;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.trick-search-clear:hover {
  background: color-mix(in srgb, var(--ui-text-muted) 24%, transparent);
  color: var(--ui-text-highlighted);
}

.trick-search-submit {
  flex: 0 0 auto;
}

.trick-search-icon {
  flex: 0 0 auto;
  color: var(--ui-text-muted);
  font-size: 18px;
}

.trick-search-input {
  width: 100%;
  border: none;
  outline: none;
  background: transparent;
  font-size: 15px;
  color: var(--ui-text-highlighted);
}

.trick-search-input::placeholder {
  color: var(--ui-text-muted);
}

.trick-toolbar-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
}

.trick-term-filter {
  min-width: 136px;
}

.trick-sort-switch {
  display: inline-flex;
  align-items: center;
  padding: 4px;
  border-radius: 999px;
  background: var(--ui-bg-muted);
  border: 1px solid color-mix(in srgb, var(--ui-border) 86%, transparent);
}

.trick-sort-btn {
  border: none;
  background: transparent;
  color: var(--ui-text-muted);
  padding: 8px 14px;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    box-shadow var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.trick-sort-btn.is-active {
  background: var(--ui-bg);
  color: var(--ui-text-highlighted);
  box-shadow: var(--shadow-sm);
}

.trick-master-filter-btn {
  border-radius: var(--radius-xl);
}

.trick-master-filter-btn.is-active {
  color: color-mix(in srgb, var(--ui-success, #10b981) 85%, var(--ui-text-highlighted));
  border-color: color-mix(in srgb, var(--ui-success, #10b981) 45%, var(--ui-border));
  background: color-mix(in srgb, var(--ui-success, #10b981) 14%, var(--ui-bg));
}

.trick-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 16px;
  justify-content: stretch;
  transition: opacity var(--dur-fast, 150ms) var(--ease-standard, ease);
}

.trick-grid.is-loading {
  opacity: 0.56;
  pointer-events: none;
}

.trick-card {
  min-height: 176px;
  border: 1px solid color-mix(in srgb, var(--ui-border) 88%, transparent);
  border-radius: var(--radius-2xl);
  padding: 18px 20px;
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--ui-primary) 8%, transparent), transparent 34%),
    var(--ui-bg);
  box-shadow: var(--shadow-sm);
  display: flex;
  flex-direction: column;
  gap: 14px;
  cursor: pointer;
  transition:
    transform var(--dur-fast, 150ms) var(--ease-out, ease),
    box-shadow var(--dur-fast, 150ms) var(--ease-standard, ease),
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease);
}

@media (hover: hover) {
  .trick-card:hover {
    transform: translate3d(0, -2px, 0);
    border-color: color-mix(in srgb, var(--ui-primary) 28%, var(--ui-border));
    box-shadow: var(--shadow-md);
  }
}

.trick-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.trick-card-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.trick-card-tag {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  color: color-mix(in srgb, var(--ui-primary) 85%, var(--ui-text-highlighted));
  background: color-mix(in srgb, var(--ui-primary) 12%, var(--ui-bg));
}

.trick-term-tone--default {
  color: color-mix(in srgb, #0b84ff 80%, var(--ui-text-highlighted));
  background: color-mix(in srgb, #0b84ff 13%, var(--ui-bg));
}

.trick-term-tone--math {
  color: color-mix(in srgb, #3b82f6 82%, var(--ui-text-highlighted));
  background: color-mix(in srgb, #3b82f6 14%, var(--ui-bg));
}

.trick-term-tone--dp {
  color: color-mix(in srgb, #ea580c 82%, var(--ui-text-highlighted));
  background: color-mix(in srgb, #fb923c 16%, var(--ui-bg));
}

.trick-term-tone--string {
  color: color-mix(in srgb, #ef4444 82%, var(--ui-text-highlighted));
  background: color-mix(in srgb, #f87171 15%, var(--ui-bg));
}

.trick-term-tone--geometry {
  color: color-mix(in srgb, #6366f1 82%, var(--ui-text-highlighted));
  background: color-mix(in srgb, #818cf8 16%, var(--ui-bg));
}

.trick-term-tone--ds {
  color: color-mix(in srgb, #10b981 82%, var(--ui-text-highlighted));
  background: color-mix(in srgb, #34d399 15%, var(--ui-bg));
}

.trick-term-tone--graph {
  color: color-mix(in srgb, #8b5cf6 82%, var(--ui-text-highlighted));
  background: color-mix(in srgb, #c4b5fd 18%, var(--ui-bg));
}

.trick-term-tone--other {
  color: var(--ui-text-muted);
  background: var(--ui-bg-muted);
}

.trick-card-tag--muted {
  color: var(--ui-text-muted);
  background: var(--ui-bg-muted);
}

.trick-status-badge--warning {
  color: color-mix(in srgb, #d97706 82%, var(--ui-text-highlighted));
  background: color-mix(in srgb, #fbbf24 18%, var(--ui-bg));
}

.trick-card-heading {
  margin: 0;
}

.trick-card-title-btn {
  appearance: none;
  border: 0;
  padding: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  width: 100%;
  display: block;
  cursor: pointer;
  border-radius: var(--radius-md);
}

.trick-card-title-btn:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--ui-primary) 82%, var(--ui-text-highlighted));
  outline-offset: 3px;
}

.trick-card-title {
  margin: 0;
  font-size: clamp(18px, 1.8vw, 21px);
  line-height: 1.28;
  color: var(--ui-text-highlighted);
  letter-spacing: -0.02em;
  word-break: break-word;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.trick-card-title :deep(p) {
  margin: 0;
}

.trick-card-keywords {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  min-height: 36px;
  align-content: flex-start;
}

.trick-card-copy {
  align-self: flex-start;
  border: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
  border-radius: 999px;
  padding: 8px 12px;
  background: var(--ui-bg-muted);
  color: var(--ui-text-highlighted);
  font-size: 13px;
  font-weight: 700;
  line-height: 1;
  cursor: pointer;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.trick-card-copy:hover {
  background: var(--ui-bg);
  border-color: color-mix(in srgb, var(--ui-primary) 28%, var(--ui-border));
}

.trick-card-copy:active {
  transform: scale(0.96);
}

.trick-card-copy.is-copied {
  border-color: color-mix(in srgb, var(--ui-success, #10b981) 45%, var(--ui-border));
  background: color-mix(in srgb, var(--ui-success, #10b981) 14%, var(--ui-bg));
  color: color-mix(in srgb, var(--ui-success, #10b981) 85%, var(--ui-text-highlighted));
}

.trick-keyword-chip {
  display: inline-flex;
  align-items: center;
  max-width: 100%;
  padding: 5px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ui-text-muted);
  background: var(--ui-bg-muted);
  border: 1px solid var(--ui-border);
  word-break: break-word;
}

.trick-keyword-chip--muted {
  color: var(--ui-text-muted);
  background: color-mix(in srgb, var(--ui-bg) 90%, white 10%);
  border-color: color-mix(in srgb, var(--ui-border) 82%, transparent);
}

.trick-card-footer {
  margin-top: auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  color: var(--ui-text-muted);
  font-size: 14px;
}

.trick-card-author {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.trick-card-author span:last-child {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.trick-card-author-icon {
  color: var(--ui-text-muted);
  font-size: 15px;
}

.trick-card-like {
  border: none;
  background: transparent;
  color: var(--ui-text-muted);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 700;
  padding: 4px 6px;
  border-radius: 999px;
  cursor: pointer;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.trick-card-like:hover:not(:disabled) {
  background: color-mix(in srgb, var(--ui-primary) 10%, transparent);
  color: var(--ui-text-highlighted);
}

.trick-card-like:active:not(:disabled) {
  transform: scale(0.94);
}

.trick-card-like.is-liked {
  color: #e11d48;
}

.trick-card-like.is-blocked {
  opacity: 0.48;
  cursor: not-allowed;
}

.trick-card-like:disabled {
  opacity: 0.6;
  cursor: wait;
}

.trick-empty {
  padding: 8px 4px 0;
}

.trick-reader {width:min(100%,840px);margin:0 auto;padding:4px 0 40px;min-width:0}
.reader-back,.reader-tags {display:flex;align-items:center;gap:8px;margin-bottom:22px}
.reader-back {background:transparent;border:0;padding:5px 0;font:inherit;font-size:14px;color:var(--ui-text-muted);cursor:pointer}
.reader-back:hover {color:var(--ui-primary-text)}
.trick-reader .trick-detail-markdown {line-height:1.9;font-size:16px;overflow-wrap:anywhere}
.trick-reader .trick-detail-markdown :deep(h1) {font-size:1.5em}
.trick-reader .trick-like-pill {border-radius:9px;min-height:40px;padding:8px 12px;font-size:14px;font-weight:500;box-shadow:none;justify-content:center;gap:6px}
.trick-reader .trick-like-pill--copy {margin-right:auto}
.trick-reader .trick-like-pill:hover:not(:disabled,.is-blocked) {border-color:currentColor}
@media(max-width:560px){
  .trick-reader .trick-reader-foot {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:22px;padding-top:16px}
  .trick-reader .trick-like-pill {width:100%;padding:8px 4px;font-size:13px}
  .trick-reader-foot:has(> :last-child:nth-child(3)) .trick-like-pill--copy {grid-column:1/-1}
  .trick-reader .trick-reader-meta {font-size:13px;padding-bottom:16px}
  .trick-reader .trick-reader-body {gap:16px}
  .trick-reader .reader-back {margin-bottom:14px}
}

.trick-modal-close {
  flex: 0 0 auto;
  width: 36px;
  height: 36px;
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  background: var(--ui-bg-muted);
  color: var(--ui-text-muted);
  font-size: 24px;
  line-height: 1;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.trick-modal-close:hover:not(:disabled) {
  background: var(--ui-bg);
  color: var(--ui-text-highlighted);
}

.trick-modal-close:active:not(:disabled) {
  transform: scale(0.92);
}

.trick-reader-body {display:grid;grid-template-columns:minmax(0,1fr);gap:24px}

.trick-reader-overview {
  display: grid;
  gap: 12px;
  min-width: 0;
}

.trick-reader-title {
  overflow-wrap:anywhere;
  text-wrap:balance;
  margin: 0;
  font-size: clamp(24px, 3vw, 34px);
  line-height: 1.18;
  letter-spacing: -0.03em;
  color: var(--ui-text-highlighted);
}

.trick-reader-title :deep(p) {
  margin: 0;
}

.trick-reader-meta > span {display:inline-flex;align-items:center;gap:6px;min-width:0;overflow-wrap:anywhere}
.trick-reader-meta svg {flex:none}
.trick-reader-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  padding-bottom:20px;
  border-bottom:1px solid var(--ui-border);
  color: var(--ui-text-muted);
  font-size: 14px;
}

.trick-reader-keywords {
  min-height: 0;
  gap: 6px;
  padding: 2px 0 0;
}

.trick-reader-manage {
  margin: 0;
  padding: 12px 14px;
  border-radius: var(--radius-2xl);
  border: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
  background: color-mix(in srgb, var(--ui-bg-muted) 84%, transparent);
  align-items: flex-start;
}

.trick-detail-markdown {
  min-width: 0;
}

.trick-detail-markdown :deep(img) {
  max-width: 100%;
  height: auto;
  border-radius: var(--radius-lg);
}

.trick-reader-editor {
  gap: 10px;
}

.trick-reader-foot {display:flex;flex-wrap:wrap;gap:10px;margin-top:32px;padding-top:20px;border-top:1px solid var(--ui-border)}

.trick-like-pill--mastery {
  color: color-mix(in srgb, var(--ui-success, #10b981) 84%, var(--ui-text-highlighted));
  border-color: color-mix(in srgb, var(--ui-success, #10b981) 38%, var(--ui-border));
  background: color-mix(in srgb, var(--ui-success, #10b981) 14%, var(--ui-bg));
}

.trick-like-pill--mastery.is-mastered {
  color: color-mix(in srgb, var(--ui-success, #10b981) 90%, var(--ui-text-highlighted));
  background: color-mix(in srgb, var(--ui-success, #10b981) 22%, var(--ui-bg));
}

.trick-like-pill--copy.is-copied {
  border-color: color-mix(in srgb, var(--ui-success, #10b981) 45%, var(--ui-border));
  background: color-mix(in srgb, var(--ui-success, #10b981) 14%, var(--ui-bg));
  color: color-mix(in srgb, var(--ui-success, #10b981) 85%, var(--ui-text-highlighted));
}

.trick-delete-modal {
  position: fixed;
  inset: 0;
  z-index: calc(var(--z-modal, 1200) + 20);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}

.trick-delete-modal-backdrop {
  position: absolute;
  inset: 0;
  background: color-mix(in srgb, #020617 52%, transparent);
  backdrop-filter: blur(10px);
}

.trick-delete-modal-card {
  position: relative;
  width: min(560px, 100%);
  display: grid;
  gap: 0;
  border-radius: 28px;
  border: 1px solid var(--ui-border-accented, var(--ui-border));
  background: var(--ui-bg, var(--ui-bg));
  box-shadow: var(--shadow-md);
  overflow: hidden;
}

.trick-delete-modal-head,
.trick-delete-modal-foot {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 18px 22px;
}

.trick-delete-modal-head {
  border-bottom: 1px solid color-mix(in srgb, var(--ui-border) 82%, transparent);
  background: var(--ui-bg, var(--ui-bg));
}

.trick-delete-modal-copy {
  display: grid;
  gap: 6px;
}

.trick-delete-modal-copy strong {
  font-size: 18px;
  color: var(--ui-text-highlighted);
}

.trick-delete-modal-copy .meta {
  margin: 0;
}

.trick-delete-modal-body {
  display: grid;
  gap: 14px;
  padding: 18px 22px;
}

.trick-delete-modal-title {
  margin: 0;
  padding: 12px 14px;
  border-radius: var(--radius-xl);
  background: color-mix(in srgb, var(--ui-bg-muted) 84%, transparent);
  color: var(--ui-text-highlighted);
  font-size: 16px;
  line-height: 1.5;
}

.trick-delete-modal-title :deep(p) {
  margin: 0;
}

.trick-delete-modal-foot {
  justify-content: flex-end;
  border-top: 1px solid color-mix(in srgb, var(--ui-border) 82%, transparent);
  background: var(--ui-bg, var(--ui-bg));
}

.trick-like-pill {
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  padding: 12px 18px;
  background: var(--ui-bg);
  color: var(--ui-text-highlighted);
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 800;
  cursor: pointer;
  box-shadow: var(--shadow-sm);
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.trick-like-pill:active:not(:disabled) {
  transform: scale(0.96);
}

.trick-like-pill.is-blocked {
  opacity: 0.52;
  cursor: not-allowed;
}

.trick-like-pill--downvote.is-downvoted {
  background: color-mix(in srgb, var(--ui-error, #dc2626) 24%, var(--ui-bg));
  color: color-mix(in srgb, var(--ui-error, #dc2626) 92%, var(--ui-text-highlighted));
}

.trick-like-pill.is-liked {
  background: color-mix(in srgb, #e11d48 15%, var(--ui-bg));
  border-color: color-mix(in srgb, #e11d48 35%, var(--ui-border));
  color: color-mix(in srgb, #e11d48 84%, var(--ui-text-highlighted));
}

.trick-like-pill:disabled {
  opacity: 0.65;
  cursor: wait;
}

.trick-submit {
  padding: 14px;
  display: grid;
  gap: 8px;
}

.trick-submit-toggle {
  margin-top: 12px;
}

.trick-share-btn {
  width: 100%;
  padding: 12px;
  font-size: 14px;
  font-weight: 600;
  border-style: dashed;
}

.trick-submit-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.trick-submit-head-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

.trick-submit-hint {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: var(--ui-text-muted);
  background: color-mix(in srgb, var(--ui-bg) 90%, white 10%);
}

.trick-field-stack {
  display: grid;
  gap: 6px;
}

.trick-field-label {
  font-size: 13px;
  font-weight: 700;
  color: var(--ui-text-highlighted);
}

.trick-collapse-btn {
  flex-shrink: 0;
}

.term-picker {
  display: grid;
  gap: 8px;
  padding: 10px 12px;
  border: 1px solid var(--ui-border);
  border-radius: var(--radius-lg);
  background: color-mix(in srgb, var(--ui-bg) 92%, transparent);
}

.term-picker-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.term-options {
  max-height: 160px;
  overflow: auto;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
}

.term-option {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
}

.term-selected {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.term-chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: var(--ui-primary);
  background: color-mix(in srgb, var(--ui-primary) 12%, var(--ui-bg));
}

.term-chip-removable {
  border: 1px solid color-mix(in srgb, var(--ui-primary) 28%, transparent);
  cursor: pointer;
}

.term-chip-removable:hover {
  transform: translateY(-1px);
  box-shadow: var(--shadow-sm);
}

.term-chip-pending {
  border: 1px dashed color-mix(in srgb, var(--ui-primary) 38%, transparent);
  cursor: pointer;
}

.pending-term-builder {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pending-term-builder .input {
  flex: 1 1 280px;
}

.add-tag-btn {
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease;
}

.add-tag-btn:hover {
  transform: translateY(-1px) scale(1.02);
  box-shadow: var(--shadow-sm);
}

.pending-term-fade-enter-active,
.pending-term-fade-leave-active {
  transition: all 0.2s ease;
}

.pending-term-fade-enter-from,
.pending-term-fade-leave-to {
  opacity: 0;
  transform: translateY(6px) scale(0.98);
}

.trick-form-reveal-enter-active,
.trick-form-reveal-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}

.trick-form-reveal-enter-from,
.trick-form-reveal-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}

.trick-filters {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 220px auto;
  gap: 8px;
  margin-bottom: 10px;
}

.trick-list-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  color: var(--ui-text-muted);
  font-size: 12px;
  margin-bottom: 4px;
}

.trick-submit h4 {
  margin: 0;
  font-size: 20px;
}

.trick-list {
  margin-top: 12px;
  padding: 10px;
  display: grid;
  gap: 10px;
}

.trick-item {
  border: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
  border-radius: var(--radius-xl);
  padding: 12px 14px;
  background: color-mix(in srgb, var(--ui-bg) 94%, white 6%);
}

.trick-item:last-child {
  border-bottom: 1px solid color-mix(in srgb, var(--ui-border) 84%, transparent);
}

.trick-item-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 4px;
}

.trick-item-title {
  margin: 0;
  font-size: 17px;
  line-height: 1.35;
  color: var(--ui-text-highlighted);
}

.trick-status-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: var(--ui-primary);
  background: color-mix(in srgb, var(--ui-primary) 14%, var(--ui-bg));
}

.trick-meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 12px;
  color: var(--ui-text-muted);
  margin-bottom: 8px;
}

.section-contributors-card {
  margin-top: 12px;
}

.trick-action-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.trick-status {
  font-size: 12px;
  color: var(--ui-text-muted);
  margin-right: 4px;
}

.trick-editor-shell {
  border: 1px solid color-mix(in srgb, var(--ui-border) 88%, transparent);
  border-radius: var(--radius-lg);
  padding: 8px;
  background: color-mix(in srgb, var(--ui-bg) 95%, white 5%);
  display: grid;
  gap: 8px;
}

.trick-editor-shell.is-expanded {
  position: fixed;
  z-index: 40;
  inset: 4vh 4vw;
  background: var(--ui-bg);
  box-shadow: var(--shadow-lg);
  padding: 14px;
}

.editor-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.editor-toolbar-label {
  color: var(--ui-text-muted);
  font-size: 12px;
}

.trick-editor-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 12px;
  min-width: 0;
}

.trick-editor-pane {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  gap: 8px;
  min-width: 0;
}

.trick-editor-pane-head {
  color: var(--ui-text-highlighted);
  font-size: 14px;
  font-weight: 700;
}

.trick-editor-textarea {
  min-height: 180px;
  height: 100%;
  resize: vertical;
  margin: 0;
}

.trick-editor-shell.is-expanded .trick-editor-textarea,
.trick-editor-shell.is-expanded .trick-editor-preview {
  min-height: calc(92vh - 170px);
}

.trick-editor-preview {
  border: 1px dashed color-mix(in srgb, var(--ui-border) 88%, transparent);
  border-radius: var(--radius-lg);
  padding: 10px;
  min-height: 180px;
  overflow: auto;
  background: color-mix(in srgb, var(--ui-bg) 96%, white 4%);
  min-width: 0;
}

.trick-editor-shell.is-expanded .trick-editor-preview {
  background: var(--ui-bg);
  border: 1px solid color-mix(in srgb, var(--ui-border) 92%, transparent);
  box-shadow: inset 0 0 0 1px
    color-mix(in srgb, var(--ui-bg) 70%, transparent);
}

.trick-edit-zone {
  display: grid;
  gap: 8px;
}

.trick-edit-review-note {
  margin: 0;
}

.trick-form-reveal-enter-active,
.trick-form-reveal-leave-active {
  transition:
    opacity 0.25s ease,
    transform 0.25s ease;
}

.trick-form-reveal-enter-from,
.trick-form-reveal-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}

.trick-markdown {
  max-width: 100%;
}

.trick-markdown :deep(img) {
  max-width: 100%;
  border-radius: var(--radius-md);
  height: auto;
}

.trick-pagination {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 6px;
}

.trick-page-list {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.trick-page-nav,
.trick-page-number {
  min-width: 40px;
  height: 36px;
  padding: 0 12px;
  border-radius: var(--radius-lg);
  border: 1px solid color-mix(in srgb, var(--ui-border) 90%, transparent);
  background: color-mix(in srgb, var(--ui-bg) 98%, white 2%);
  color: var(--ui-text-highlighted);
  font-size: 13px;
  font-weight: 700;
  transition:
    transform 0.15s ease,
    border-color 0.15s ease,
    background 0.15s ease,
    box-shadow 0.15s ease;
}

.trick-page-nav:hover:not(:disabled),
.trick-page-number:hover:not(:disabled) {
  border-color: color-mix(in srgb, var(--ui-primary) 28%, var(--ui-border));
  box-shadow: 0 8px 18px rgba(15, 23, 42, 0.08);
  transform: translateY(-1px);
}

.trick-page-nav:disabled,
.trick-page-number:disabled {
  cursor: not-allowed;
  opacity: 0.55;
  box-shadow: none;
}

.trick-page-number.is-active {
  background: color-mix(in srgb, var(--ui-primary) 14%, var(--ui-bg));
  border-color: color-mix(in srgb, var(--ui-primary) 34%, var(--ui-border));
  color: var(--ui-primary);
}

.trick-page-ellipsis {
  min-width: 24px;
  text-align: center;
  color: var(--ui-text-muted);
  font-weight: 700;
}

@media (max-width: 720px) {
  .extra-head {
    flex-direction: column;
  }

  .extra-head-actions,
  .extra-head-actions .btn {
    width: 100%;
  }

  .page-editor-grid {
    grid-template-columns: 1fr;
  }

  .trick-hero,
  .trick-toolbar {
    display: grid;
    grid-template-columns: 1fr;
  }

  .trick-hero {
    gap: 12px;
  }

  .trick-contribution-head,
  .trick-contribution-row {
    flex-direction: column;
  }

  .trick-contribution-row-side {
    justify-items: start;
  }

  .trick-hero-action,
  .trick-toolbar-actions,
  .trick-toolbar-actions > * {
    width: 100%;
  }

  .trick-toolbar-actions {
    justify-content: stretch;
  }

  .trick-sort-switch {
    width: 100%;
    justify-content: stretch;
  }

  .trick-sort-btn {
    flex: 1 1 0;
  }

  .trick-editor-grid {
    grid-template-columns: 1fr;
  }

  .trick-submit,
  .trick-list {
    padding: 12px;
  }

  .term-options {
    grid-template-columns: 1fr;
  }

  .trick-filters {
    grid-template-columns: 1fr;
  }

  .trick-grid {
    grid-template-columns: 1fr;
  }

  .trick-delete-modal {
    padding: 12px;
  }

  .trick-delete-modal-head,
  .trick-delete-modal-body,
  .trick-delete-modal-foot {
    padding-left: 16px;
    padding-right: 16px;
  }
}

@media (min-width: 1181px) and (max-width: 1440px) {
  .trick-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}

@media (min-width: 861px) and (max-width: 1180px) {
  .trick-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (min-width: 721px) and (max-width: 860px) {
  .trick-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 560px) {
  .trick-meta-row {
    display: grid;
    gap: 4px;
  }

  .trick-action-row {
    gap: 6px;
  }

  .trick-action-row .btn {
    flex: 1 1 calc(50% - 6px);
  }
}

.trick-submit,
.trick-list,
.page-editor {
  border: 1px solid color-mix(in srgb, var(--ui-border) 88%, transparent);
  border-radius: var(--radius-xl);
  background: color-mix(in srgb, var(--ui-bg) 98%, white 2%);
  box-shadow: var(--shadow-sm);
  backdrop-filter: none;
  padding: 16px;
}

.trick-item {
  padding: 14px;
  border: 1px solid color-mix(in srgb, var(--ui-border) 82%, transparent);
  border-radius: var(--radius-xl);
  background: color-mix(in srgb, var(--ui-bg) 95%, white 5%);
}

.trick-item:last-child {
  border-bottom: 1px solid color-mix(in srgb, var(--ui-border) 82%, transparent);
}

.page-markdown {
  padding-top: 12px;
}

.trick-heading {display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}
.trick-heading .section-contributors-card {margin:0;padding:0;border:none;background:none;box-shadow:none}
.trick-heading .trick-hero-action {width:auto;border-radius:8px;padding:9px 13px;font-size:14px;font-weight:600;box-shadow:none;background:var(--ui-primary-text);color:white}
.trick-heading .trick-hero-action:hover {filter:brightness(.92)}
.trick-space .trick-toolbar {padding:12px;border-radius:12px;box-shadow:none}
@media(min-width:1050px){
  .trick-space .trick-term-slot {width:180px;flex:0 0 180px;min-width:0}
  .trick-space .trick-toolbar-actions {max-width:640px}
}
.trick-search-field .field-shell {flex:1;min-width:0}
.trick-search-field :deep(input) {font-size:14px;width:100%}
.trick-space .trick-card {border-radius:12px;box-shadow:none;background:var(--ui-bg);padding:18px;gap:12px}
.trick-space .trick-card:hover {border-color:var(--ui-primary)}
.trick-space .trick-card-head:empty {display:none}
.trick-excerpt {font-size:14px;line-height:1.65;color:var(--ui-text-toned);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
.trick-space .trick-card-copy {display:inline-flex;gap:6px;align-items:center;border-radius:7px}
.trick-space .trick-card-footer {border-top:1px solid var(--ui-border);padding-top:12px;margin-top:auto}
@media(max-width:680px){.trick-heading .trick-hero-action {font-size:13px;padding:8px 10px}}
</style>
