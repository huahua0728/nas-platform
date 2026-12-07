<template>
	<div class="nas-task-card-grid">
		<div
			v-for="row in rows"
			:key="row.id"
			class="nas-task-card"
			:class="{ 'nas-task-card--active': isActiveTaskStatus(row.status) }"
		>
			<div class="nas-task-card__head">
				<TruncateTooltip :text="row.task_name" :lines="1" class="nas-task-card__name" />
				<div class="nas-task-card__head-actions">
					<el-tag :type="taskStatusTagType(row.status)" size="small">
						{{ row.status_label || taskStatusLabel(row.status) }}
					</el-tag>
					<el-dropdown trigger="click" @command="(cmd: string) => onCommand(cmd, row)">
						<el-button class="nas-task-card__more" link size="small">
							<el-icon><MoreFilled /></el-icon>
						</el-button>
						<template #dropdown>
							<el-dropdown-menu>
								<el-dropdown-item v-if="canSubmitTask(row)" command="submit">提交</el-dropdown-item>
								<el-dropdown-item v-if="canCancelTask(row)" command="cancel">取消</el-dropdown-item>
								<el-dropdown-item command="delete" divided>
									<span style="color: var(--el-color-danger)">删除</span>
								</el-dropdown-item>
							</el-dropdown-menu>
						</template>
					</el-dropdown>
				</div>
			</div>
			<TruncateTooltip
				:text="`${row.algorithm_name || row.algorithm_code} · ${row.dataset_name || '-'}`"
				:lines="1"
				class="nas-task-card__meta"
			/>
			<TaskPhaseProgress
				:task="row"
				compact
				:show-steps="isActiveTaskStatus(row.status)"
				:show-meta="isActiveTaskStatus(row.status)"
			/>
			<div class="nas-task-card__metrics">
				<div class="nas-task-card__metric">
					<div class="label">{{ isZeroCostTask(row) ? '搜索代理分数' : '搜索 acc' }}</div>
					<div class="value">
						{{ row.search_acc != null ? `${row.search_acc}${isZeroCostTask(row) ? '' : '%'}` : '-' }}
					</div>
				</div>
				<div class="nas-task-card__metric">
					<div class="label">重训 acc</div>
					<div class="value">{{ row.eval_acc != null ? `${row.eval_acc}%` : '未重训' }}</div>
				</div>
			</div>
			<div class="nas-task-card__actions">
				<el-button type="primary" link size="small" @click="emit('detail', row)">详情</el-button>
				<el-button type="primary" link size="small" @click="emit('log', row)">日志</el-button>
				<el-button v-if="showRetrain(row)" type="success" link size="small" @click="emit('retrain', row)">
					重训
				</el-button>
				<el-button type="primary" link size="small" @click="emit('compare', row)">对比</el-button>
			</div>
		</div>
		<el-empty v-if="!rows.length" description="暂无匹配任务" :image-size="80" style="grid-column: 1 / -1" />
	</div>
</template>

<script lang="ts" setup>
import { MoreFilled } from '@element-plus/icons-vue';
import { isActiveTaskStatus, taskStatusLabel, taskStatusTagType } from '../shared/statusStyle';
import TruncateTooltip from '../shared/TruncateTooltip.vue';
import TaskPhaseProgress from '../shared/TaskPhaseProgress.vue';
import { canCancelTask, canSubmitTask } from './taskActions';
import { taskSupportsRetrain } from './capabilities';
import { isZeroCostTask } from './sampleMetrics';
import type { NasTask } from './types';

defineProps<{ rows: NasTask[] }>();
const emit = defineEmits<{
	(e: 'detail', row: NasTask): void;
	(e: 'log', row: NasTask): void;
	(e: 'retrain', row: NasTask): void;
	(e: 'compare', row: NasTask): void;
	(e: 'submit', row: NasTask): void;
	(e: 'cancel', row: NasTask): void;
	(e: 'delete', row: NasTask): void;
}>();

const showRetrain = (row: NasTask) =>
	taskSupportsRetrain(row) && !['pending', 'running'].includes(row.status);

const onCommand = (command: string, row: NasTask) => {
	if (command === 'submit') emit('submit', row);
	else if (command === 'cancel') emit('cancel', row);
	else if (command === 'delete') emit('delete', row);
};
</script>

<style scoped lang="scss">
@import '../shared/nasTheme.scss';

.nas-task-card :deep(.task-phase-progress) {
	margin-bottom: 10px;
}

.nas-task-card__head-actions {
	display: inline-flex;
	align-items: center;
	gap: 4px;
	flex-shrink: 0;
}

.nas-task-card__more {
	padding: 0 4px;
	min-height: auto;
}
</style>
