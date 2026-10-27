<template>
	<el-dialog v-model="visible" title="重训评估" width="600px" :close-on-click-modal="false" @close="resetForm">
		<el-alert
			title="按搜索出的架构从头训练, 以测试集精度评估架构真实质量(耗时通常远大于搜索阶段)"
			type="info"
			:closable="false"
			show-icon
			style="margin-bottom: 16px"
		/>
		<el-alert
			v-if="alignWarnings.length"
			:title="alignWarnings.join(' ')"
			type="warning"
			:closable="false"
			show-icon
			style="margin-bottom: 12px"
		/>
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
			style="margin-bottom: 12px"
			title="paper 档重训说明"
			:description="retrainScaleNote"
		/>
		<el-form ref="formRef" :model="form" :rules="rules" label-width="120px">
			<template v-if="schema && Object.keys(schema).length">
				<el-form-item v-for="(s, key) in schema" :key="key" :label="s.label || key" :prop="'params.' + key">
					<el-input-number
						v-if="s.type === 'number'"
						v-model="form.params[key]"
						:min="s.min"
						:max="s.max"
						:step="s.step || 1"
						style="width: 100%"
					/>
					<el-switch v-else-if="s.type === 'boolean'" v-model="form.params[key]" />
					<el-select v-else-if="s.type === 'select'" v-model="form.params[key]" style="width: 100%">
						<el-option v-for="opt in s.options" :key="opt" :label="opt" :value="opt" />
					</el-select>
					<el-input v-else v-model="form.params[key]" />
					<div v-if="s.helper" class="param-helper">{{ s.helper }}</div>
				</el-form-item>
			</template>
			<el-empty v-else description="该算法未配置重训参数" :image-size="60" />
		</el-form>
		<template #footer>
			<el-button @click="visible = false">取消</el-button>
			<el-button type="primary" :loading="submitting" :disabled="!Object.keys(schema || {}).length" @click="submit">
				提交重训
			</el-button>
		</template>
	</el-dialog>
</template>

<script lang="ts" setup>
import { ref, reactive, computed } from 'vue';
import { ElMessage } from 'element-plus';
import { GetAll as GetAlgorithms } from '../algorithm/api';
import { RetrainTask } from './api';
import { hasPresets, normalizeCapabilities } from './capabilities';
import {
	applyPresetToParams,
	getRetrainPresetHintsForAlgorithm,
	getRetrainPresetsForAlgorithm,
	getPresetLabels,
	getRetrainScaleNote,
	inheritRetrainFromSearch,
	inferSearchPreset,
	type SearchPreset,
} from './presets';

const presetKeys = computed(() => {
	const keys = Object.keys(getRetrainPresetsForAlgorithm(algoCaps.value || undefined, algorithmCode.value, algorithmRecord.value));
	return (keys.length ? keys : ['quick', 'demo', 'paper']) as SearchPreset[];
});
const presetLabels = computed(() => getPresetLabels(algorithmRecord.value || undefined, algorithmCode.value));

const emit = defineEmits(['success']);

const visible = ref(false);
const submitting = ref(false);
const formRef = ref();
const taskId = ref<number | null>(null);
const schema = ref<Record<string, any>>({});
const showPresets = ref(false);
const algorithmCode = ref<string | undefined>();
const algorithmRecord = ref<{ preset_catalog?: any; code?: string } | null>(null);
const algoCaps = ref<ReturnType<typeof normalizeCapabilities> | null>(null);
const searchParams = ref<Record<string, any>>({});
const preset = ref<SearchPreset>('quick');
const matchedPreset = ref<SearchPreset>('quick');
const presetHint = computed(() => {
	const same = preset.value === matchedPreset.value;
	const hints = getRetrainPresetHintsForAlgorithm(
		algoCaps.value || undefined,
		algorithmCode.value,
		algorithmRecord.value || undefined,
	);
	const base = hints[preset.value];
	return same ? `已按搜索档位预填「${presetLabels.value[preset.value] || preset.value}」, 可直接提交。${base || ''}` : base || '';
});
const retrainScaleNote = computed(() => getRetrainScaleNote(algorithmRecord.value || undefined, algorithmCode.value));

const form = reactive<any>({
	params: {} as Record<string, any>,
});

const alignWarnings = computed(() => {
	const warnings: string[] = [];
	const sp = searchParams.value || {};
	const rp = form.params || {};
	(['init_channels', 'layers'] as const).forEach((key) => {
		const sv = sp[key];
		const rv = rp[key];
		if (sv == null || sv === '' || rv == null || rv === '') return;
		const sn = Number(sv);
		const rn = Number(rv);
		if (Number.isNaN(sn) || Number.isNaN(rn)) return;
		if (rn < sn) {
			warnings.push(`重训 ${key}=${rv} 小于搜索 ${key}=${sv}, 提交将被后端拒绝。`);
		} else if (rn > sn) {
			warnings.push(`重训 ${key}=${rv} 大于搜索 ${key}=${sv}, paper 档放大评估属正常设计。`);
		}
	});
	return warnings;
});

const syncInheritedParams = () => {
	form.params = inheritRetrainFromSearch(searchParams.value, form.params);
};

// 数值范围校验: 依据重训参数定义动态生成, 与创建任务表单一致
const rules = computed(() => {
	const base: any = {};
	for (const key of Object.keys(schema.value || {})) {
		const s = schema.value[key];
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

const resetForm = () => {
	taskId.value = null;
	schema.value = {};
	searchParams.value = {};
	form.params = {};
	showPresets.value = false;
	algorithmRecord.value = null;
	preset.value = 'quick';
	matchedPreset.value = 'quick';
};

const onPresetChange = () => {
	if (!showPresets.value) return;
	const presetMap = getRetrainPresetsForAlgorithm(
		algoCaps.value || undefined,
		algorithmCode.value,
		algorithmRecord.value || undefined,
	);
	applyPresetToParams(schema.value, form.params, presetMap[preset.value]);
	syncInheritedParams();
};

// 打开对话框: 拉取算法的重训参数定义, 优先回填上次重训使用的参数, 否则用默认值
const open = async (row: any) => {
	visible.value = true;
	taskId.value = row.id;
	form.params = {};
	const res: any = await GetAlgorithms();
	const algo = (res.data || []).find((a: any) => a.id === row.algorithm);
	algorithmCode.value = algo?.code || row.algorithm_code;
	algorithmRecord.value = algo || null;
	searchParams.value = row.params || {};
	schema.value = algo?.retrain_params_schema || {};
	algoCaps.value = normalizeCapabilities(
		algo?.capabilities_normalized || algo?.capabilities || row.algorithm_capabilities,
		algorithmCode.value,
	);
	showPresets.value = hasPresets(algoCaps.value, algorithmCode.value);
	matchedPreset.value = inferSearchPreset(algoCaps.value, row.params, algorithmCode.value);
	preset.value = matchedPreset.value;
	for (const key of Object.keys(schema.value)) {
		form.params[key] = schema.value[key].default;
	}
	if (showPresets.value) onPresetChange();
	else syncInheritedParams();
	if (row.params?.device && Object.prototype.hasOwnProperty.call(form.params, 'device')) {
		form.params.device = row.params.device;
	}
};

const submit = async () => {
	try {
		await formRef.value.validate();
	} catch (e) {
		return; // 表单校验未通过, 错误已在表单内提示
	}
	if (!taskId.value) return;
	submitting.value = true;
	try {
		await RetrainTask(taskId.value, { ...form.params });
		ElMessage.success('重训任务已提交执行');
		visible.value = false;
		emit('success', taskId.value ?? undefined);
	} catch (e) {
		// 后端参数校验等失败, 错误已由请求拦截器统一提示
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
	margin-bottom: 16px;
	flex-wrap: wrap;
}
.preset-hint {
	color: #909399;
	font-size: 12px;
}
.param-helper {
	margin-top: 4px;
	color: #909399;
	font-size: 12px;
	line-height: 1.4;
}
</style>
