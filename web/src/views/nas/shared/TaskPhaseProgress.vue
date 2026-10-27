<template>
	<div class="task-phase-progress" :class="{ 'task-phase-progress--compact': compact }">
		<div v-if="showSteps" class="phase-steps">
			<div class="phase-step" :class="`phase-step--${searchState}`">
				<div class="phase-step__indicator">
					<el-icon v-if="searchState === 'done'" class="phase-step__icon"><Check /></el-icon>
					<el-icon v-else-if="searchState === 'failed'" class="phase-step__icon"><Close /></el-icon>
					<span v-else class="phase-step__num">1</span>
				</div>
				<div class="phase-step__body">
					<div class="phase-step__label">架构搜索</div>
					<div v-if="!compact && searchState === 'active'" class="phase-step__detail">
						{{ searchDetail }}
					</div>
					<div v-else-if="!compact && searchState === 'done'" class="phase-step__detail phase-step__detail--muted">
						已完成
					</div>
				</div>
			</div>

			<div class="phase-connector" :class="{ 'phase-connector--done': searchState === 'done' }" />

			<div v-if="retrainVisible" class="phase-step" :class="`phase-step--${retrainState}`">
				<div class="phase-step__indicator">
					<el-icon v-if="retrainState === 'done'" class="phase-step__icon"><Check /></el-icon>
					<el-icon v-else-if="retrainState === 'failed'" class="phase-step__icon"><Close /></el-icon>
					<span v-else class="phase-step__num">2</span>
				</div>
				<div class="phase-step__body">
					<div class="phase-step__label">重训评估</div>
					<div v-if="!compact && retrainState === 'active'" class="phase-step__detail">
						{{ retrainDetail }}
					</div>
					<div v-else-if="!compact && retrainState === 'pending'" class="phase-step__detail phase-step__detail--muted">
						待开始
					</div>
				</div>
			</div>
		</div>

		<div v-if="showOverallBar" class="phase-overall">
			<div class="phase-overall__head">
				<span class="phase-overall__label">{{ phaseText }}</span>
				<span class="phase-overall__pct">{{ Math.round(task?.progress || 0) }}%</span>
			</div>
			<el-progress
				:percentage="Math.round(task?.progress || 0)"
				:stroke-width="compact ? 6 : 10"
				:status="progressStatus"
				:show-text="false"
			/>
		</div>

		<div v-if="showMeta" class="phase-meta">
			<span v-if="etaText" class="phase-meta__item phase-meta__item--eta">
				<el-icon><Timer /></el-icon>
				预计剩余 {{ etaText }}
			</span>
			<span v-if="elapsedText" class="phase-meta__item">
				已运行 {{ elapsedText }}
			</span>
			<span v-if="activePhaseEpochText" class="phase-meta__item">
				{{ activePhaseEpochText }}
			</span>
		</div>
	</div>
</template>

<script lang="ts" setup>
import { computed } from 'vue';
import { Check, Close, Timer } from '@element-plus/icons-vue';
import { isActiveTaskStatus } from './statusStyle';
import {
	currentPhaseLabel,
	elapsedSeconds,
	estimateRemainingSeconds,
	formatDuration,
	getRetrainStepState,
	getSearchStepState,
	phaseProgressText,
	showRetrainStep,
} from './taskProgress';
import type { NasTask } from '../task/types';

const props = withDefaults(
	defineProps<{
		task: NasTask | null;
		compact?: boolean;
		showSteps?: boolean;
		showOverallBar?: boolean;
		showMeta?: boolean;
	}>(),
	{
		compact: false,
		showSteps: true,
		showOverallBar: true,
		showMeta: true,
	},
);

const searchState = computed(() => getSearchStepState(props.task));
const retrainState = computed(() => getRetrainStepState(props.task));
const retrainVisible = computed(() => showRetrainStep(props.task));

const phaseText = computed(() => {
	if (!props.task) return '进度';
	if (props.task.status === 'pending') return '排队等待中';
	return phaseProgressText(props.task);
});

const searchDetail = computed(() => {
	if (!props.task || props.task.current_phase === 'retrain') return '';
	const current = props.task.current_epoch ?? 0;
	const total = props.task.phase_total_epochs || props.task.total_epochs || 0;
	if (total <= 0) return '进行中';
	return `${current}/${total}`;
});

const retrainDetail = computed(() => {
	if (!props.task || props.task.current_phase !== 'retrain') return '';
	const current = props.task.current_epoch ?? 0;
	const total = props.task.phase_total_epochs || props.task.total_epochs || 0;
	if (total <= 0) return '进行中';
	return `${current}/${total} 轮`;
});

const progressStatus = computed(() => {
	if (props.task?.status === 'failed') return 'exception';
	if (props.task?.status === 'success') return 'success';
	return undefined;
});

const etaText = computed(() => {
	const sec = estimateRemainingSeconds(props.task);
	return sec != null ? formatDuration(sec) : '';
});

const elapsedText = computed(() => {
	if (!props.task) return '';
	const sec = elapsedSeconds(props.task);
	if (sec == null) return '';
	if (!isActiveTaskStatus(props.task.status) && props.task.status !== 'success' && props.task.status !== 'failed') {
		return '';
	}
	return formatDuration(sec);
});

const activePhaseEpochText = computed(() => {
	if (!props.task || !isActiveTaskStatus(props.task.status)) return '';
	return `${currentPhaseLabel(props.task)} · ${props.task.current_epoch ?? 0}/${props.task.phase_total_epochs || props.task.total_epochs || '?'}`;
});
</script>

<style scoped lang="scss">
.task-phase-progress {
	padding: 14px 16px;
	border-radius: var(--nas-card-radius, 12px);
	background: var(--el-fill-color-lighter);
	border: 1px solid var(--el-border-color-lighter);
	margin-bottom: 16px;

	&--compact {
		padding: 10px 12px;
		margin-bottom: 12px;
	}
}

.phase-steps {
	display: flex;
	align-items: flex-start;
	gap: 0;
	margin-bottom: 12px;
}

.phase-step {
	display: flex;
	align-items: flex-start;
	gap: 10px;
	flex: 1;
	min-width: 0;

	&__indicator {
		width: 28px;
		height: 28px;
		border-radius: 50%;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
		font-size: 13px;
		font-weight: 600;
		background: var(--el-fill-color);
		border: 2px solid var(--el-border-color);
		color: var(--el-text-color-secondary);
		transition: all 0.2s ease;
	}

	&__icon {
		font-size: 14px;
	}

	&__body {
		min-width: 0;
		padding-top: 4px;
	}

	&__label {
		font-size: 13px;
		font-weight: 600;
		color: var(--el-text-color-primary);
	}

	&__detail {
		font-size: 12px;
		color: var(--el-text-color-regular);
		margin-top: 2px;

		&--muted {
			color: var(--el-text-color-secondary);
		}
	}

	&--active &__indicator {
		background: var(--el-color-primary-light-9);
		border-color: var(--el-color-primary);
		color: var(--el-color-primary);
		box-shadow: 0 0 0 3px var(--el-color-primary-light-8);
		animation: phase-pulse 2s ease-in-out infinite;
	}

	&--done &__indicator {
		background: var(--el-color-success-light-9);
		border-color: var(--el-color-success);
		color: var(--el-color-success);
	}

	&--failed &__indicator {
		background: var(--el-color-danger-light-9);
		border-color: var(--el-color-danger);
		color: var(--el-color-danger);
	}

	&--pending &__indicator {
		opacity: 0.75;
	}
}

.phase-connector {
	width: 32px;
	height: 2px;
	background: var(--el-border-color);
	margin-top: 14px;
	flex-shrink: 0;
	transition: background 0.2s ease;

	&--done {
		background: var(--el-color-success);
	}
}

.task-phase-progress--compact .phase-connector {
	width: 20px;
}

.phase-overall {
	margin-bottom: 8px;

	&__head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 6px;
		font-size: 12px;
	}

	&__label {
		color: var(--el-text-color-regular);
	}

	&__pct {
		font-weight: 600;
		font-variant-numeric: tabular-nums;
		color: var(--el-text-color-primary);
	}
}

.phase-meta {
	display: flex;
	flex-wrap: wrap;
	gap: 8px 16px;
	font-size: 12px;
	color: var(--el-text-color-secondary);

	&__item {
		display: inline-flex;
		align-items: center;
		gap: 4px;

		&--eta {
			color: var(--el-color-primary);
			font-weight: 500;
		}
	}
}

@keyframes phase-pulse {
	0%,
	100% {
		box-shadow: 0 0 0 3px var(--el-color-primary-light-8);
	}
	50% {
		box-shadow: 0 0 0 5px var(--el-color-primary-light-9);
	}
}
</style>
