<template>
	<div class="nas-gallery-toolbar">
		<div v-if="showViewToggle" class="nas-view-toggle" style="margin: 0">
			<span class="toggle-label">视图</span>
			<el-radio-group :model-value="viewMode" size="small" @update:model-value="onViewModeChange">
				<el-radio-button value="table">表格</el-radio-button>
				<el-radio-button value="card">卡片</el-radio-button>
			</el-radio-group>
		</div>
		<slot name="filters" />
		<div v-if="$slots.actions" class="nas-gallery-toolbar__actions">
			<slot name="actions" />
		</div>
	</div>
</template>

<script lang="ts" setup>
const props = withDefaults(
	defineProps<{
		viewMode?: 'table' | 'card';
		showViewToggle?: boolean;
	}>(),
	{
		viewMode: 'card',
		showViewToggle: true,
	},
);

const emit = defineEmits<{ (e: 'update:viewMode', value: 'table' | 'card'): void }>();

const onViewModeChange = (value: string | number | boolean | undefined) => {
	if (value === 'table' || value === 'card') {
		emit('update:viewMode', value);
	}
};
</script>

<style scoped lang="scss">
@import './nasTheme.scss';

.toggle-label {
	font-size: 13px;
	color: var(--el-text-color-secondary);
}
</style>
