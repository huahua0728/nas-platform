<template>
	<div class="nas-empty-guide">
		<div class="nas-empty-guide__icon">{{ icon }}</div>
		<div class="nas-empty-guide__title">{{ title }}</div>
		<div class="nas-empty-guide__desc">{{ description }}</div>
		<el-space wrap>
			<el-button v-if="primaryText" type="primary" @click="$emit('primary')">{{ primaryText }}</el-button>
			<el-button v-if="secondaryText" @click="$emit('secondary')">{{ secondaryText }}</el-button>
		</el-space>
	</div>
</template>

<script lang="ts" setup>
withDefaults(
	defineProps<{
		title?: string;
		description?: string;
		icon?: string;
		primaryText?: string;
		secondaryText?: string;
	}>(),
	{
		title: '暂无数据',
		description: '',
		icon: '🧪',
	},
);

defineEmits<{ (e: 'primary'): void; (e: 'secondary'): void }>();
</script>

<style scoped lang="scss">
.nas-empty-guide {
	text-align: center;
	padding: 48px 24px;
	border-radius: 12px;
	border: 1px dashed var(--el-border-color);
	background: var(--el-fill-color-lighter);
	margin: 12px;

	&__icon {
		font-size: 42px;
		margin-bottom: 12px;
	}

	&__title {
		font-size: 18px;
		font-weight: 600;
		margin-bottom: 8px;
		color: var(--el-text-color-primary);
	}

	&__desc {
		font-size: 13px;
		color: var(--el-text-color-secondary);
		margin-bottom: 16px;
		line-height: 1.6;
		max-width: 520px;
		margin-left: auto;
		margin-right: auto;
	}
}
</style>
