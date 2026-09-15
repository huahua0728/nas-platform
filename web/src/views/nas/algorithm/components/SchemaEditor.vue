<template>
	<div class="schema-editor">
		<div v-for="(row, i) in rows" :key="i" class="schema-row">
			<el-input v-model="row.key" placeholder="参数标识" style="width: 140px" @change="emitSchema" />
			<el-input v-model="row.label" placeholder="中文标签" style="width: 140px" @change="emitSchema" />
			<el-select v-model="row.type" style="width: 110px" @change="() => onTypeChange(row)">
				<el-option label="数字" value="number" />
				<el-option label="开关" value="boolean" />
				<el-option label="下拉" value="select" />
				<el-option label="文本" value="text" />
			</el-select>
			<el-input
				v-if="row.type === 'select'"
				:model-value="formatOptions(row.options)"
				placeholder="选项,逗号分隔"
				style="width: 160px"
				@update:model-value="(v) => setOptions(row, v)"
			/>
			<el-input-number
				v-if="row.type === 'number'"
				v-model="row.def"
				:controls="false"
				placeholder="默认值"
				style="width: 120px"
				@change="emitSchema"
			/>
			<el-switch v-else-if="row.type === 'boolean'" v-model="row.def" @change="emitSchema" />
			<el-input v-else v-model="row.def" placeholder="默认值" style="width: 120px" @change="emitSchema" />
			<el-button type="danger" text @click="removeRow(i)">删除</el-button>
		</div>
		<el-button type="primary" text @click="addRow">+ 添加参数</el-button>
	</div>
</template>

<script lang="ts" setup>
import { ref, watch } from 'vue';
import { ElMessageBox } from 'element-plus';

// 参数定义可视化编辑器: 逐行维护 参数标识/中文标签/类型/默认值, 并同步默认参数
// eslint-disable-next-line no-unused-vars
const props = defineProps<{ modelValue?: any; syncDefaults?: (v: any) => void }>();
const emit = defineEmits(['update:modelValue']);

const rows = ref<any[]>([]);

const DEFAULT_DEVICE_OPTIONS = ['auto', 'cuda', 'mps', 'cpu'];

const formatOptions = (options?: string[]) => (options || []).join(', ');

const setOptions = (row: any, value: string) => {
	row.options = value
		.split(',')
		.map((s) => s.trim())
		.filter(Boolean);
	emitSchema();
};

const onTypeChange = (row: any) => {
	if (row.type === 'select') {
		if (!row.options?.length) {
			row.options = row.key === 'device' ? [...DEFAULT_DEVICE_OPTIONS] : [];
		}
		if (row.def === true || row.def === false || row.def === undefined || row.def === null || row.def === '') {
			row.def = row.options?.[0] || 'auto';
		}
	}
	emitSchema();
};

// 由 params_schema 对象生成行数据
const init = () => {
	rows.value = Object.entries(props.modelValue || {}).map(([key, def]: [string, any]) => ({
		key,
		label: def?.label || '',
		type: def?.type || 'number',
		def: def?.default,
		min: def?.min,
		max: def?.max,
		step: def?.step,
		options: def?.options,
		placeholder: def?.placeholder,
		helper: def?.helper,
		help: def?.help,
	}));
};
init();

// 当前行数据还原成 schema 对象, 用于与外部值比对避免循环刷新
const currentSchema = () => {
	const schema: any = {};
	rows.value.forEach((r) => {
		if (!r.key) return;
		const item: any = { label: r.label || r.key, type: r.type, default: r.def };
		if (r.min !== undefined && r.min !== null && r.min !== '') item.min = r.min;
		if (r.max !== undefined && r.max !== null && r.max !== '') item.max = r.max;
		if (r.step !== undefined && r.step !== null && r.step !== '') item.step = r.step;
		if (r.placeholder) item.placeholder = r.placeholder;
		if (r.helper) item.helper = r.helper;
		if (r.help) item.help = r.help;
		if (r.type === 'select' && r.options) item.options = r.options;
		schema[r.key] = item;
	});
	return schema;
};

watch(
	() => props.modelValue,
	(v) => {
		if (JSON.stringify(v) !== JSON.stringify(currentSchema())) init();
	}
);

// 行变更时回写 params_schema, 并把默认值同步进 default_params(已存在的键保留面板中改过的值)
const emitSchema = () => {
	emit('update:modelValue', currentSchema());
	syncDefaults();
};

// 默认值同步进 default_params(已存在的键保留面板中改过的值), 通过回调避免直接改prop
const syncDefaults = () => {
	if (!props.syncDefaults) return;
	const defaults: any = {};
	rows.value.forEach((r) => {
		if (!r.key) return;
		defaults[r.key] = r.def;
	});
	props.syncDefaults(defaults);
};

const addRow = () => {
	rows.value.push({ key: '', label: '', type: 'number', def: undefined });
};

const removeRow = async (i: number) => {
	const row = rows.value[i];
	const name = row?.label || row?.key || '该参数';
	try {
		await ElMessageBox.confirm(`确定删除参数「${name}」吗？`, '确认删除', {
			confirmButtonText: '确认',
			cancelButtonText: '取消',
			type: 'warning',
		});
	} catch {
		return;
	}
	rows.value.splice(i, 1);
	emitSchema();
};
</script>

<style scoped>
.schema-row {
	display: flex;
	align-items: center;
	gap: 8px;
	margin-bottom: 10px;
}
</style>
