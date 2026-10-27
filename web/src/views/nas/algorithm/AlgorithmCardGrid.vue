<template>
	<div class="nas-algo-gallery-grid">
		<div v-for="row in rows" :key="row.id" class="nas-algo-gallery-card" :class="{ 'is-disabled': row.status === false }">
			<div class="nas-algo-gallery-card__head">
				<div>
					<div class="nas-algo-gallery-card__name">{{ row.name }}</div>
					<div class="nas-algo-gallery-card__code">{{ row.code }}</div>
				</div>
				<el-tag :type="row.status !== false ? 'success' : 'info'" size="small">
					{{ row.status !== false ? '启用' : '停用' }}
				</el-tag>
			</div>
			<el-tag size="small" type="primary" effect="plain">{{ categoryLabel(row.category) }}</el-tag>
			<TruncateTooltip
				:text="row.paper || '暂无论文信息'"
				:lines="2"
				class="nas-algo-gallery-card__paper"
			/>
			<div class="nas-algo-gallery-card__meta">
				<span>参数项 {{ paramCount(row) }}</span>
				<span v-if="compatibleCount(row) > 0">· 兼容 {{ compatibleCount(row) }} 个数据集</span>
				<span v-else-if="row.supported_task_types?.length">· 支持 {{ row.supported_task_types.join('/') }}</span>
			</div>
			<div v-if="row.recommendationHint" class="nas-algo-gallery-card__hint">{{ row.recommendationHint }}</div>
			<div class="nas-algo-gallery-card__desc-wrap">
				<TruncateTooltip
					v-if="row.description"
					:text="row.description"
					:lines="2"
					class="nas-algo-gallery-card__desc"
				/>
			</div>
			<div class="nas-algo-gallery-card__actions">
				<el-button
					type="success"
					link
					size="small"
					:disabled="row.status === false"
					@click="emit('create-task', row)"
				>
					创建任务
				</el-button>
				<el-button type="primary" link size="small" @click="emit('view', row)">查看</el-button>
				<el-button type="primary" link size="small" @click="emit('edit', row)">编辑</el-button>
			</div>
		</div>
		<el-empty v-if="!rows.length" description="暂无匹配算法" :image-size="80" style="grid-column: 1 / -1" />
	</div>
</template>

<script lang="ts" setup>
import { ALGORITHM_CATEGORY_LABELS } from '../shared/statusStyle';
import { countCompatibleDatasets } from '../shared/selectionGuide';
import TruncateTooltip from '../shared/TruncateTooltip.vue';

const props = defineProps<{ rows: any[]; datasets?: any[] }>();
const emit = defineEmits<{
	(e: 'view', row: any): void;
	(e: 'edit', row: any): void;
	(e: 'create-task', row: any): void;
}>();

const categoryLabel = (c?: string) => ALGORITHM_CATEGORY_LABELS[c || ''] || c || '其他';
const paramCount = (row: any) => Object.keys(row.params_schema || {}).length;
const compatibleCount = (row: any) =>
	props.datasets?.length ? countCompatibleDatasets(row, props.datasets) : 0;
</script>

<style scoped lang="scss">
@import '../shared/nasTheme.scss';

.nas-algo-gallery-grid {
	display: grid;
	grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
	gap: 16px;
	padding: 0 12px 12px;
}

.nas-algo-gallery-card {
	display: flex;
	flex-direction: column;
	border-radius: var(--nas-card-radius);
	border: 1px solid var(--el-border-color-lighter);
	background: var(--el-bg-color);
	padding: 16px;
	transition: box-shadow 0.2s ease, border-color 0.2s ease;

	&:hover {
		box-shadow: 0 8px 24px rgba(0, 0, 0, 0.06);
		border-color: var(--el-color-primary-light-5);
	}

	&.is-disabled {
		opacity: 0.72;
	}

	&__head {
		display: flex;
		justify-content: space-between;
		gap: 8px;
		margin-bottom: 10px;
	}

	&__name {
		font-size: 16px;
		font-weight: 700;
	}

	&__code {
		font-size: 12px;
		color: var(--el-text-color-secondary);
		margin-top: 2px;
	}

	&__paper {
		margin: 10px 0;
		font-size: 12px;
		color: var(--el-text-color-regular);
		min-height: 36px;
	}

	&__meta {
		font-size: 12px;
		color: var(--el-text-color-secondary);
		margin-bottom: 8px;
	}

	&__hint {
		font-size: 11px;
		color: var(--el-color-primary);
		margin-bottom: 8px;
		line-height: 1.4;
	}

	&__desc-wrap {
		min-height: 36px;
		margin-bottom: 4px;
	}

	&__desc {
		font-size: 12px;
		color: var(--el-text-color-secondary);
	}

	&__actions {
		display: flex;
		gap: 4px;
		margin-top: auto;
		padding-top: 8px;
		flex-shrink: 0;
	}
}
</style>
