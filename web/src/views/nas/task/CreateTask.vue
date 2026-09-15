<template>
	<el-dialog v-model="visible" title="创建NAS任务" width="600px" :close-on-click-modal="false" @close="resetForm">
		<el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
			<el-form-item label="任务名称" prop="task_name">
				<el-input v-model="form.task_name" placeholder="不填则自动生成(算法-数据集)" clearable />
			</el-form-item>
			<el-form-item label="选择算法" prop="algorithm">
				<el-select v-model="form.algorithm" placeholder="请选择算法" style="width: 100%" @change="onAlgorithmChange">
					<el-option v-for="item in algorithms" :key="item.id" :label="item.name" :value="item.id">
						<span>{{ item.name }}</span>
						<span style="float: right; color: #8492a6; font-size: 12px">{{ item.paper }}</span>
					</el-option>
				</el-select>
			</el-form-item>
			<el-form-item label="选择数据集" prop="dataset">
				<el-select
					v-model="form.dataset"
					:placeholder="datasetPlaceholder"
					:disabled="!form.algorithm || !compatibleDatasets.length"
					style="width: 100%"
				>
					<el-option v-for="item in compatibleDatasets" :key="item.id" :label="item.name" :value="item.id">
						<span>{{ item.name }}</span>
						<span style="float: right; color: #8492a6; font-size: 12px">{{ item.num_classes }}类 / {{ item.image_size }}x{{ item.image_size }}</span>
					</el-option>
				</el-select>
				<div v-if="form.algorithm && !compatibleDatasets.length" class="param-helper" style="color: #e6a23c">
					当前算法不支持任何已启用数据集, 请先在数据集管理中检查 task_type 或更换算法。
				</div>
			</el-form-item>

			<!-- 根据算法 params_schema 动态渲染的参数表单 -->
			<template v-if="selectedAlgorithm">
				<el-divider content-position="left">算法参数</el-divider>
				<!-- 参数档位: 由 API preset_catalog 驱动(DARTS/RSPS 等) -->
				<div v-if="showPresets" class="preset-row">
					<el-radio-group v-model="preset" size="small" @change="onPresetChange">
						<el-radio-button v-for="key in presetKeys" :key="key" :value="key">{{ presetLabels[key] || key }}</el-radio-button>
					</el-radio-group>
					<span class="preset-hint">{{ presetHint }}</span>
				</div>
				<el-alert
					v-if="showPresets && preset === 'paper'"
					type="warning"
					:closable="false"
					show-icon
					class="steps-alert"
					title="paper 档说明"
					:description="retrainScaleNote"
				/>
				<el-alert
					v-if="usesWarmupSteps"
					type="info"
					:closable="false"
					show-icon
					class="steps-alert"
					:title="`任务总步数: ${searchTotalSteps} (= 超网预热 ${form.params.warmup_epochs ?? 0} + 随机采样 ${form.params.num_samples ?? 0})`"
					description="本算法无「搜索轮次(epochs)」字段; 进度条按预热 + 采样总步数推进。"
				/>
				<el-alert
					v-else-if="searchTotalSteps > 0"
					type="info"
					:closable="false"
					show-icon
					class="steps-alert"
					:title="searchStepsAlertTitle"
				/>
				<el-form-item
					v-for="(schema, key) in selectedAlgorithm.params_schema"
					:key="key"
					:label="schema.label || key"
					:prop="'params.' + key"
				>
					<el-input-number
						v-if="schema.type === 'number'"
						v-model="form.params[key]"
						:min="schema.min"
						:max="schema.max"
						:step="schema.step || 1"
						style="width: 100%"
					/>
					<el-switch v-else-if="schema.type === 'boolean'" v-model="form.params[key]" />
					<el-select v-else-if="schema.type === 'select'" v-model="form.params[key]" style="width: 100%">
						<el-option v-for="opt in schema.options" :key="opt" :label="opt" :value="opt" />
					</el-select>
					<el-input v-else v-model="form.params[key]" />
					<div v-if="schema.helper" class="param-helper">{{ schema.helper }}</div>
				</el-form-item>
			</template>
		</el-form>
		<template #footer>
			<el-button @click="visible = false">取消</el-button>
			<el-button type="primary" :loading="submitting" @click="submit">提交任务</el-button>
		</template>
	</el-dialog>
</template>

<script lang="ts" setup>
import { ref, reactive, computed } from 'vue';
import { ElMessage } from 'element-plus';
import { GetAll as GetAlgorithms } from '../algorithm/api';
import { GetAll as GetDatasets } from '../dataset/api';
import { filterDatasetsForAlgorithm } from '../shared/datasetCompat';
import { AddObj, SubmitTask } from './api';
import { hasPresets, normalizeCapabilities, usesWarmupPlusSamples } from './capabilities';
import {
	applyPresetToParams,
	getRetrainScaleNote,
	getSearchPresetHintsForAlgorithm,
	getPresetLabels,
	getSearchPresetsForAlgorithm,
	resolveSearchTotalSteps,
	type SearchPreset,
} from './presets';

const presetKeys = computed(() => {
	const keys = Object.keys(getSearchPresetsForAlgorithm(algoCaps.value, algorithmCode.value, selectedAlgorithm.value));
	return (keys.length ? keys : ['quick', 'demo', 'paper']) as SearchPreset[];
});
const presetLabels = computed(() => getPresetLabels(selectedAlgorithm.value, algorithmCode.value));

const emit = defineEmits(['success']);

const visible = ref(false);
const submitting = ref(false);
const formRef = ref();
const algorithms = ref<any[]>([]);
const allDatasets = ref<any[]>([]);
const selectedAlgorithm = ref<any>(null);
const compatibleDatasets = computed(() =>
	filterDatasetsForAlgorithm(allDatasets.value, selectedAlgorithm.value),
);
const datasetPlaceholder = computed(() => {
	if (!form.algorithm) return '请先选择算法';
	if (!compatibleDatasets.value.length) return '无兼容数据集';
	return '请选择数据集';
});
const preset = ref<SearchPreset>('quick');
const algorithmCode = computed(() => selectedAlgorithm.value?.code as string | undefined);
const algoCaps = computed(() =>
	normalizeCapabilities(
		selectedAlgorithm.value?.capabilities_normalized || selectedAlgorithm.value?.capabilities,
		algorithmCode.value,
	),
);
const showPresets = computed(() => hasPresets(algoCaps.value, algorithmCode.value));
const usesWarmupSteps = computed(() => usesWarmupPlusSamples(algoCaps.value, algorithmCode.value));
const presetHint = computed(
	() => getSearchPresetHintsForAlgorithm(algoCaps.value, algorithmCode.value, selectedAlgorithm.value)[preset.value],
);
const retrainScaleNote = computed(() => getRetrainScaleNote(selectedAlgorithm.value, algorithmCode.value));
const searchTotalSteps = computed(() => resolveSearchTotalSteps(algoCaps.value, form.params, algorithmCode.value));
const searchStepsAlertTitle = computed(() => {
	const fields = algoCaps.value.search_steps_fields || [];
	if (fields.length === 1 && fields[0] === 'num_cycles') {
		return `进化轮数: ${searchTotalSteps.value}`;
	}
	return `搜索轮次: ${searchTotalSteps.value}`;
});

const form = reactive<any>({
	task_name: '',
	algorithm: null,
	dataset: null,
	params: {} as Record<string, any>,
});

// 表单校验规则: 固定项(算法/数据集必选) + 依据算法参数定义动态生成的数值范围校验
const rules = computed(() => {
	const base: any = {
		algorithm: [{ required: true, message: '请选择算法', trigger: 'change' }],
		dataset: [{ required: true, message: '请选择数据集', trigger: 'change' }],
	};
	const schema = selectedAlgorithm.value?.params_schema || {};
	for (const key of Object.keys(schema)) {
		const s = schema[key];
		if (s?.type !== 'number') continue;
		base[`params.${key}`] = [
			{
				validator: (_rule: any, value: any, callback: any) => {
					// 允许留空, 提交时由后端用默认值补全
					if (value === undefined || value === null || value === '') return callback();
					const num = Number(value);
					if (Number.isNaN(num)) return callback(new Error(`${s.label || key}必须是数值`));
					if (s.min !== undefined && num < s.min) return callback(new Error(`${s.label || key}不能小于${s.min}`));
					if (s.max !== undefined && num > s.max) return callback(new Error(`${s.label || key}不能大于${s.max}`));
					callback();
				},
				trigger: 'blur',
			},
		];
	}
	return base;
});

// 切换算法时, 用该算法的默认参数填充表单, 并清除旧的参数校验提示
const fillParamsFromAlgorithm = () => {
	form.params = {};
	const schema = selectedAlgorithm.value?.params_schema || {};
	for (const key of Object.keys(schema)) {
		const def = selectedAlgorithm.value?.default_params?.[key];
		form.params[key] = def !== undefined ? def : schema[key].default;
	}
};

const onPresetChange = () => {
	if (!showPresets.value) return;
	const presetMap = getSearchPresetsForAlgorithm(algoCaps.value, algorithmCode.value, selectedAlgorithm.value);
	applyPresetToParams(selectedAlgorithm.value.params_schema || {}, form.params, presetMap[preset.value]);
};

const onAlgorithmChange = (id: number) => {
	selectedAlgorithm.value = algorithms.value.find((a) => a.id === id) || null;
	preset.value = 'quick';
	fillParamsFromAlgorithm();
	onPresetChange();
	if (form.dataset && !compatibleDatasets.value.some((d) => d.id === form.dataset)) {
		form.dataset = null;
	}
	formRef.value?.clearValidate();
};

const open = async () => {
	visible.value = true;
	const [algoRes, dsRes]: any = await Promise.all([GetAlgorithms(), GetDatasets()]);
	algorithms.value = (algoRes.data || []).filter((a: any) => a.status);
	allDatasets.value = (dsRes.data || []).filter((d: any) => d.status);
};

const resetForm = () => {
	form.task_name = '';
	form.algorithm = null;
	form.dataset = null;
	form.params = {};
	selectedAlgorithm.value = null;
	preset.value = 'quick';
};

const submit = async () => {
	try {
		await formRef.value.validate();
	} catch (e) {
		return; // 表单校验未通过, 错误已在表单内提示
	}
	submitting.value = true;
	try {
		const res: any = await AddObj({ ...form });
		const id = res?.data?.id ?? res?.id;
		if (id) await SubmitTask(id);
		ElMessage.success('任务已创建并提交执行');
		visible.value = false;
		emit('success');
	} catch (e) {
		// 后端参数/兼容性等校验失败, 错误已由请求拦截器统一提示
	} finally {
		submitting.value = false;
	}
};

defineExpose({ open });
</script>

<style scoped>
.preset-row {
	display: flex;
	align-items: center;
	gap: 12px;
	margin-bottom: 12px;
	flex-wrap: wrap;
}
.preset-hint {
	color: #909399;
	font-size: 12px;
}
.steps-alert {
	margin-bottom: 12px;
}
.param-helper {
	margin-top: 4px;
	color: #909399;
	font-size: 12px;
	line-height: 1.4;
}
</style>
