<template>
	<div class="nas-dataset-gallery-grid">
		<div
			v-for="row in rows"
			:key="row.id"
			class="nas-dataset-gallery-card"
			:class="{ 'is-disabled': row.status === false }"
		>
			<div class="nas-dataset-gallery-card__head">
				<span :class="datasetNameClass(row.data_source_type)" class="nas-dataset-gallery-card__name">
					{{ row.name }}
				</span>
				<el-tag :type="row.status !== false ? 'success' : 'info'" size="small">
					{{ row.status !== false ? '启用' : '停用' }}
				</el-tag>
			</div>
			<div class="nas-dataset-gallery-card__tags">
				<el-tag size="small" :type="dataSourceTagType(row.data_source_type)">{{ row.data_source_label || dataSourceLabel(row.data_source_type) }}</el-tag>
				<el-tag size="small" type="info" effect="plain">{{ taskTypeLabel(row.task_type) }}</el-tag>
			</div>
			<div class="nas-dataset-gallery-card__specs">
				<div class="spec-item">
					<div class="label">类别数</div>
					<div class="value">{{ row.num_classes ?? '-' }}</div>
				</div>
				<div class="spec-item">
					<div class="label">分辨率</div>
					<div class="value">{{ row.image_size ?? '-' }}×{{ row.image_size ?? '-' }}</div>
				</div>
			</div>
			<div class="nas-dataset-gallery-card__code">
				标识: {{ row.code }}
				<span v-if="compatibleCount(row) > 0"> · 兼容 {{ compatibleCount(row) }} 个算法</span>
			</div>
			<div class="nas-dataset-gallery-card__desc-wrap">
				<TruncateTooltip
					v-if="row.description"
					:text="row.description"
					:lines="3"
					class="nas-dataset-gallery-card__desc"
				/>
			</div>
			<div class="nas-dataset-gallery-card__actions">
				<el-button type="primary" link size="small" @click="emit('view', row)">查看</el-button>
				<el-button type="primary" link size="small" @click="emit('edit', row)">编辑</el-button>
				<el-button type="danger" link size="small" @click="emit('delete', row)">删除</el-button>
			</div>
		</div>
		<el-empty v-if="!rows.length" description="暂无匹配数据集" :image-size="80" style="grid-column: 1 / -1" />
	</div>
</template>

<script lang="ts" setup>
import { datasetNameClass, DATA_SOURCE_DICT, type DatasetDataSourceType } from './dataSource';
import { countCompatibleAlgorithms } from '../shared/selectionGuide';
import TruncateTooltip from '../shared/TruncateTooltip.vue';

const props = defineProps<{ rows: any[]; algorithms?: any[] }>();
const emit = defineEmits<{
	(e: 'view', row: any): void;
	(e: 'edit', row: any): void;
	(e: 'delete', row: any): void;
}>();

const dataSourceLabel = (type?: DatasetDataSourceType) =>
	DATA_SOURCE_DICT.find((d) => d.value === type)?.label || '自动下载';

const dataSourceTagType = (type?: DatasetDataSourceType) => {
	if (type === 'manual_path') return 'warning';
	if (type === 'manual_download') return 'danger';
	return 'success';
};

const taskTypeLabel = (type?: string) => {
	const map: Record<string, string> = {
		classification: '图像分类',
		detection: '目标检测',
		segmentation: '图像分割',
		other: '其他',
	};
	return map[type || ''] || type || '-';
};

const compatibleCount = (row: any) =>
	props.algorithms?.length ? countCompatibleAlgorithms(row, props.algorithms) : 0;
</script>

<style scoped lang="scss">
@import '../shared/nasTheme.scss';

.nas-dataset-gallery-grid {
	display: grid;
	grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
	gap: 16px;
	padding: 0 12px 12px;
	align-items: stretch;
}

.nas-dataset-gallery-card {
	display: flex;
	flex-direction: column;
	border-radius: var(--nas-card-radius);
	border: 1px solid var(--el-border-color-lighter);
	background: var(--el-bg-color);
	padding: 16px;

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

	&__tags {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		margin-bottom: 12px;
	}

	&__specs {
		display: grid;
		grid-template-columns: repeat(2, 1fr);
		gap: 8px;
		margin-bottom: 10px;
	}

	.spec-item {
		padding: 8px 10px;
		border-radius: 8px;
		background: var(--el-fill-color-light);

		.label {
			font-size: 11px;
			color: var(--el-text-color-secondary);
		}

		.value {
			font-weight: 600;
			font-variant-numeric: tabular-nums;
		}
	}

	&__code {
		font-size: 12px;
		color: var(--el-text-color-secondary);
		margin-bottom: 8px;
	}

	&__desc-wrap {
		min-height: 54px;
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

<style scoped>
.nas-dataset-name--manual-path {
	color: var(--el-color-warning);
}

.nas-dataset-name--manual-download {
	color: var(--el-color-danger);
}
</style>
