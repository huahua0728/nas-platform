<template>
	<div class="selection-guide">
		<div class="selection-guide__head" @click="expanded = !expanded">
			<div>
				<div class="selection-guide__title">{{ title }}</div>
				<div class="selection-guide__desc">{{ description }}</div>
			</div>
			<el-icon class="selection-guide__chevron" :class="{ 'is-open': expanded }">
				<ArrowDown />
			</el-icon>
		</div>

		<el-collapse-transition>
			<div v-show="expanded" class="selection-guide__body">
				<el-table v-loading="loading" :data="rows" border size="small" max-height="360">
					<el-table-column prop="name" label="算法" min-width="120" show-overflow-tooltip />
					<el-table-column prop="categoryLabel" label="类别" width="110" align="center" />
					<el-table-column label="兼容数据集" width="100" align="center">
						<template #default="{ row }">
							<el-tooltip v-if="row.compatibleDatasets.length" :content="row.compatibleDatasets.join('、')" placement="top">
								<span>{{ row.compatibleCount }} 个</span>
							</el-tooltip>
							<span v-else>0</span>
						</template>
					</el-table-column>
					<el-table-column label="历史最佳重训 acc" width="130" align="center">
						<template #default="{ row }">
							<el-button
								v-if="row.bestEvalAcc != null"
								link
								type="success"
								@click="emit('view-task', row.bestTaskId)"
							>
								{{ row.bestEvalAcc }}%
							</el-button>
							<span v-else class="muted">暂无</span>
						</template>
					</el-table-column>
					<el-table-column prop="searchCostLabel" label="搜索成本" width="110" align="center" />
					<el-table-column label="推荐组合" min-width="180" show-overflow-tooltip>
						<template #default="{ row }">
							<span>{{ row.recommendationHint || '—' }}</span>
						</template>
					</el-table-column>
					<el-table-column label="操作" width="140" align="center" fixed="right">
						<template #default="{ row }">
							<el-button link type="primary" size="small" @click="emit('create-task', row.code)">创建任务</el-button>
						</template>
					</el-table-column>
				</el-table>
			</div>
		</el-collapse-transition>
	</div>
</template>

<script lang="ts" setup>
import { ref } from 'vue';
import { ArrowDown } from '@element-plus/icons-vue';
import type { AlgorithmGuideRow } from './selectionGuide';

defineProps<{
	title?: string;
	description?: string;
	rows: AlgorithmGuideRow[];
	loading?: boolean;
}>();

const emit = defineEmits<{
	(e: 'create-task', algorithmCode: string): void;
	(e: 'view-task', taskId: number | null): void;
}>();

const expanded = ref(false);
</script>

<style scoped lang="scss">
@import './nasTheme.scss';

.selection-guide {
	margin: 0 12px 16px;
	border: 1px solid var(--el-border-color-lighter);
	border-radius: var(--nas-card-radius);
	background: var(--el-bg-color);
	overflow: hidden;

	&__head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 14px 16px;
		cursor: pointer;
		user-select: none;

		&:hover {
			background: var(--el-fill-color-light);
		}
	}

	&__title {
		font-size: 15px;
		font-weight: 600;
	}

	&__desc {
		margin-top: 4px;
		font-size: 12px;
		color: var(--el-text-color-secondary);
	}

	&__chevron {
		transition: transform 0.2s ease;

		&.is-open {
			transform: rotate(180deg);
		}
	}

	&__body {
		padding: 0 16px 16px;
	}

	.muted {
		color: var(--el-text-color-secondary);
	}
}
</style>
