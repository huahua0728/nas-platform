<template>
	<div class="params-preview">
		<el-empty v-if="!entries.length" description="暂无参数定义" :image-size="40" />
		<div v-for="item in entries" :key="item.key" class="param-cell">
			<span class="param-label">{{ item.label }}</span>
			<el-input-number
				v-if="item.schema?.type === 'number'"
				:model-value="item.value"
				:min="item.schema?.min"
				:max="item.schema?.max"
				:step="item.schema?.step || 1"
				:controls="false"
				style="width: 100%"
				@update:model-value="(v: any) => update(item.key, v)"
			/>
			<el-switch v-else-if="item.schema?.type === 'boolean'" :model-value="item.value" @update:model-value="(v: any) => update(item.key, v)" />
			<el-input v-else :model-value="item.value" @update:model-value="(v: any) => update(item.key, v)" />
		</div>
	</div>
</template>

<script lang="ts" setup>
import { computed } from 'vue';

// 默认参数编辑面板: 按参数定义的中文标签与类型渲染对应控件, 修改后回写表单
const props = defineProps<{ modelValue?: any; schema?: any }>();
const emit = defineEmits(['update:modelValue']);

// 以参数定义为基准遍历, 缺省值取已存默认参数或定义中的default
const entries = computed(() => {
	const schema = props.schema || {};
	const params = props.modelValue || {};
	return Object.entries(schema).map(([key, def]: [string, any]) => ({
		key,
		label: def?.label || key,
		schema: def,
		value: params[key] !== undefined ? params[key] : def?.default,
	}));
});

const update = (key: string, value: any) => {
	emit('update:modelValue', { ...(props.modelValue || {}), [key]: value });
};
</script>

<style scoped>
.params-preview {
	display: grid;
	grid-template-columns: repeat(2, 1fr);
	gap: 12px 24px;
	width: 100%;
	padding: 12px 16px;
	background: var(--el-fill-color-light);
	border: 1px solid var(--el-border-color-lighter);
	border-radius: 6px;
}
.param-cell {
	display: flex;
	align-items: center;
}
.param-label {
	width: 80px;
	margin-right: 12px;
	text-align: right;
	color: var(--el-text-color-secondary);
}
.param-cell > :last-child {
	flex: 1;
}
</style>
