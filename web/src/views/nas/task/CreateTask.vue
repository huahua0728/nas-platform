<template>
	<el-dialog
		v-model="visible"
		title="创建 NAS 任务"
		width="960px"
		class="nas-create-dialog"
		:close-on-click-modal="false"
		@close="onClose"
	>
		<el-steps :active="step" finish-status="success" align-center class="create-steps">
			<el-step title="选择算法" />
			<el-step title="选择数据集" />
			<el-step title="参数配置" />
			<el-step title="确认提交" />
		</el-steps>

		<div class="step-body">
			<!-- Step 0: 算法 -->
			<div v-show="step === 0">
				<div v-if="availableRecommendations.length" class="recommend-section">
					<div class="recommend-section__head">
						<span class="recommend-section__title">推荐组合</span>
						<span class="recommend-section__hint">一键填充算法、数据集与 quick 档参数</span>
					</div>
					<div class="recommend-grid">
						<div
							v-for="item in availableRecommendations"
							:key="item.id"
							class="recommend-card"
							:class="{ 'recommend-card--active': activeRecommendationId === item.id }"
							@click="applyRecommendation(item)"
						>
							<div class="recommend-card__icon">{{ item.icon }}</div>
							<div class="recommend-card__title">{{ item.title }}</div>
							<div class="recommend-card__subtitle">{{ item.subtitle }}</div>
							<div class="recommend-card__desc">{{ item.description }}</div>
							<div v-if="item.etaHint" class="recommend-card__eta">{{ item.etaHint }}</div>
						</div>
					</div>
				</div>
				<div class="create-picker">
					<div class="create-picker__categories">
						<span class="create-picker__label">算法类别</span>
						<div class="create-picker__tags">
							<button
								v-for="item in algorithmCategoryOptions"
								:key="item.value"
								type="button"
								class="create-picker__tag"
								:class="{ 'create-picker__tag--active': selectedAlgoCategory === item.value }"
								@click="onAlgoCategoryChange(item.value)"
							>
								{{ item.label }}
								<span class="create-picker__tag-count">{{ algorithmCountByCategory[item.value] || 0 }}</span>
							</button>
						</div>
					</div>
					<div class="create-picker__panel">
						<div class="create-picker__panel-head">
							<span class="create-picker__panel-title">算法</span>
							<span v-if="selectedAlgoCategory" class="create-picker__panel-count">
								{{ filteredAlgorithms.length }} / {{ algorithms.length }}
							</span>
						</div>
						<div v-if="!selectedAlgoCategory" class="create-picker__hint">请先选择上方算法类别</div>
						<div v-else class="nas-algo-card-grid">
							<div
								v-for="item in filteredAlgorithms"
								:key="item.id"
								class="nas-algo-card"
								:class="{ 'nas-algo-card--selected': form.algorithm === item.id }"
								@click="selectAlgorithm(item.id)"
							>
								<div class="nas-algo-card__name">{{ item.name }}</div>
								<el-tag size="small" type="info">{{ categoryLabel(item.category) }}</el-tag>
								<div class="nas-algo-card__paper">{{ item.paper || '暂无论文信息' }}</div>
							</div>
						</div>
						<el-empty
							v-if="selectedAlgoCategory && !filteredAlgorithms.length"
							description="该类别下暂无可用算法"
							:image-size="60"
						/>
					</div>
				</div>
				<el-alert
					v-if="form.algorithm && !compatibleDatasets.length"
					type="warning"
					:closable="false"
					show-icon
					title="当前算法不支持任何已启用数据集"
					description="请更换算法，或在数据集管理中检查任务类型与算法 supported_task_types 是否一致。"
					class="steps-alert"
				/>
				<el-empty v-if="!algorithms.length" description="暂无可用算法" :image-size="60" />
			</div>

			<!-- Step 1: 数据集 -->
			<div v-show="step === 1">
				<el-alert
					v-if="selectedAlgorithm"
					type="info"
					:closable="false"
					show-icon
					class="steps-alert"
					:title="`已选算法: ${selectedAlgorithm.name}`"
					:description="`共 ${compatibleDatasets.length} 个兼容数据集`"
				/>
				<div class="create-picker">
					<div class="create-picker__categories">
						<span class="create-picker__label">任务类型</span>
						<div class="create-picker__tags">
							<button
								v-for="item in datasetTaskTypeOptions"
								:key="item.value"
								type="button"
								class="create-picker__tag create-picker__tag--dataset"
								:class="{ 'create-picker__tag--active': selectedDatasetTaskType === item.value }"
								@click="onDatasetTaskTypeChange(item.value)"
							>
								{{ item.label }}
								<span class="create-picker__tag-count">{{ datasetCountByTaskType[item.value] || 0 }}</span>
							</button>
						</div>
					</div>
					<div class="create-picker__panel">
						<div class="create-picker__panel-head">
							<span class="create-picker__panel-title create-picker__panel-title--dataset">数据集</span>
							<span v-if="selectedDatasetTaskType" class="create-picker__panel-count">
								{{ filteredCompatibleDatasets.length }} / {{ compatibleDatasets.length }}
							</span>
						</div>
						<div v-if="!compatibleDatasets.length" class="create-picker__hint">
							无兼容数据集，请返回上一步更换算法
						</div>
						<div v-else-if="!selectedDatasetTaskType" class="create-picker__hint">请先选择上方任务类型</div>
						<div v-else class="nas-dataset-pick-grid">
							<div
								v-for="item in filteredCompatibleDatasets"
								:key="item.id"
								class="nas-dataset-pick-card"
								:class="{ 'nas-dataset-pick-card--selected': form.dataset === item.id }"
								@click="selectDataset(item.id)"
							>
								<div class="nas-dataset-pick-card__name">{{ item.name }}</div>
								<div class="nas-dataset-pick-card__meta">
									{{ item.num_classes }} 类 · {{ item.image_size }}×{{ item.image_size }}
								</div>
								<div class="nas-dataset-pick-card__code">{{ item.code }}</div>
							</div>
						</div>
						<el-empty
							v-if="selectedDatasetTaskType && compatibleDatasets.length && !filteredCompatibleDatasets.length"
							description="该任务类型下无兼容数据集"
							:image-size="60"
						/>
					</div>
				</div>
				<el-form-item label="任务名称" label-width="80px" style="margin-top: 16px">
					<el-input v-model="form.task_name" placeholder="不填则自动生成(算法-数据集)" clearable />
				</el-form-item>
			</div>

			<!-- Step 2: 参数 -->
			<div v-show="step === 2">
				<template v-if="selectedAlgorithm">
					<div v-if="showPresets" class="preset-row">
						<el-radio-group v-model="preset" size="small" @change="onPresetChange">
							<el-radio-button v-for="key in presetKeys" :key="key" :value="key">
								{{ presetLabels[key] || key }}
							</el-radio-button>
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
					<el-form ref="formRef" :model="form" :rules="rules" label-width="130px" class="nas-create-params-form">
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
					</el-form>
				</template>
			</div>

			<!-- Step 3: 确认 -->
			<div v-show="step === 3">
				<div class="nas-create-summary">
					<div><strong>算法:</strong> {{ selectedAlgorithm?.name || '-' }}</div>
					<div><strong>数据集:</strong> {{ selectedDataset?.name || '-' }}</div>
					<div><strong>任务名称:</strong> {{ form.task_name || '自动生成' }}</div>
					<div v-if="showPresets"><strong>参数档位:</strong> {{ presetLabels[preset] || preset }}</div>
					<div v-if="searchTotalSteps > 0"><strong>预计搜索步数/轮次:</strong> {{ searchTotalSteps }}</div>
					<div v-if="paramSummary.length" style="margin-top: 8px">
						<strong>关键参数:</strong>
						<div v-for="line in paramSummary" :key="line">{{ line }}</div>
					</div>
				</div>
			</div>
		</div>

		<template #footer>
			<el-button @click="visible = false">取消</el-button>
			<el-button v-if="step > 0" @click="prevStep">上一步</el-button>
			<el-button v-if="step < 3" type="primary" :disabled="!canNext" @click="nextStep">下一步</el-button>
			<el-button v-else type="primary" :loading="submitting" @click="submit">提交任务</el-button>
		</template>
	</el-dialog>
</template>

<script lang="ts" setup>
import { ref, reactive, computed } from 'vue';
import { ElMessage } from 'element-plus';
import { GetAll as GetAlgorithms } from '../algorithm/api';
import { GetAll as GetDatasets } from '../dataset/api';
import { filterDatasetsForAlgorithm } from '../shared/datasetCompat';
import { ALGORITHM_CATEGORY_LABELS, ALGORITHM_CATEGORY_OPTIONS } from '../shared/statusStyle';

const DATASET_TASK_TYPE_DICT = [
	{ value: 'classification', label: '图像分类' },
	{ value: 'detection', label: '目标检测' },
	{ value: 'segmentation', label: '图像分割' },
	{ value: 'other', label: '其他' },
] as const;
import { AddObj, SubmitTask } from './api';
import type { CreateTaskPreset } from './types';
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
import { TASK_RECOMMENDATIONS, type TaskRecommendation } from './taskRecommendations';

const emit = defineEmits<{ success: []; closed: [] }>();

const visible = ref(false);
const submitting = ref(false);
const step = ref(0);
const activeRecommendationId = ref('');
const formRef = ref();
const algorithms = ref<any[]>([]);
const allDatasets = ref<any[]>([]);
const selectedAlgorithm = ref<any>(null);
const compatibleDatasets = computed(() =>
	filterDatasetsForAlgorithm(allDatasets.value, selectedAlgorithm.value),
);
const selectedDataset = computed(() => compatibleDatasets.value.find((d) => d.id === form.dataset) || null);
const selectedAlgoCategory = ref<string | null>(null);
const selectedDatasetTaskType = ref<string | null>(null);

const normalizeAlgoCategory = (category?: string) => {
	if (!category || category === 'rl') return 'reinforcement';
	return category;
};

const algorithmCountByCategory = computed(() => {
	const map: Record<string, number> = {};
	for (const algo of algorithms.value) {
		const cat = normalizeAlgoCategory(algo.category);
		map[cat] = (map[cat] || 0) + 1;
	}
	return map;
});

const algorithmCategoryOptions = computed(() =>
	ALGORITHM_CATEGORY_OPTIONS.filter(
		(item) => item.value !== 'rl' && (algorithmCountByCategory.value[item.value] || 0) > 0,
	),
);

const filteredAlgorithms = computed(() => {
	if (!selectedAlgoCategory.value) return [];
	return algorithms.value.filter((a) => normalizeAlgoCategory(a.category) === selectedAlgoCategory.value);
});

const datasetCountByTaskType = computed(() => {
	const map: Record<string, number> = {};
	for (const ds of compatibleDatasets.value) {
		const t = ds.task_type || 'other';
		map[t] = (map[t] || 0) + 1;
	}
	return map;
});

const datasetTaskTypeOptions = computed(() =>
	DATASET_TASK_TYPE_DICT.filter((item) => (datasetCountByTaskType.value[item.value] || 0) > 0),
);

const filteredCompatibleDatasets = computed(() => {
	if (!selectedDatasetTaskType.value) return [];
	return compatibleDatasets.value.filter((d) => (d.task_type || 'other') === selectedDatasetTaskType.value);
});
const preset = ref<SearchPreset>('quick');
const algorithmCode = computed(() => selectedAlgorithm.value?.code as string | undefined);
const algoCaps = computed(() =>
	normalizeCapabilities(
		selectedAlgorithm.value?.capabilities_normalized || selectedAlgorithm.value?.capabilities,
		algorithmCode.value,
	),
);
const presetKeys = computed(() => {
	const keys = Object.keys(getSearchPresetsForAlgorithm(algoCaps.value, algorithmCode.value, selectedAlgorithm.value));
	return (keys.length ? keys : ['quick', 'demo', 'paper']) as SearchPreset[];
});
const presetLabels = computed(() => getPresetLabels(selectedAlgorithm.value, algorithmCode.value));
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

const rules = computed(() => {
	const base: any = {};
	const schema = selectedAlgorithm.value?.params_schema || {};
	for (const key of Object.keys(schema)) {
		const s = schema[key];
		if (s?.type !== 'number') continue;
		base[`params.${key}`] = [
			{
				validator: (_rule: any, value: any, callback: any) => {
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

const paramSummary = computed(() => {
	const schema = selectedAlgorithm.value?.params_schema || {};
	return Object.keys(schema)
		.slice(0, 8)
		.map((key) => {
			const s = schema[key];
			const val = form.params[key];
			if (val === undefined || val === null || val === '') return null;
			return `${s.label || key}: ${val}`;
		})
		.filter(Boolean) as string[];
});

const canNext = computed(() => {
	if (step.value === 0) return !!form.algorithm && compatibleDatasets.value.length > 0;
	if (step.value === 1) return !!form.dataset;
	if (step.value === 2) return !!selectedAlgorithm.value;
	return true;
});

const categoryLabel = (category?: string) => ALGORITHM_CATEGORY_LABELS[category || ''] || category || '其他';

const isRecommendationAvailable = (item: TaskRecommendation) => {
	const algo = algorithms.value.find((a) => a.code === item.algorithmCode);
	const dataset = allDatasets.value.find((d) => d.code === item.datasetCode);
	if (!algo || !dataset) return false;
	return filterDatasetsForAlgorithm([dataset], algo).length > 0;
};

const availableRecommendations = computed(() => TASK_RECOMMENDATIONS.filter(isRecommendationAvailable));

const applyRecommendation = (item: TaskRecommendation) => {
	const algo = algorithms.value.find((a) => a.code === item.algorithmCode);
	const dataset = allDatasets.value.find((d) => d.code === item.datasetCode);
	if (!algo || !dataset) {
		ElMessage.warning('推荐组合所需算法或数据集未启用');
		return;
	}
	selectAlgorithm(algo.id);
	selectedAlgoCategory.value = normalizeAlgoCategory(algo.category);
	if (compatibleDatasets.value.some((d) => d.id === dataset.id)) {
		selectedDatasetTaskType.value = dataset.task_type || 'other';
		form.dataset = dataset.id;
	}
	if (presetKeys.value.includes(item.preset)) {
		preset.value = item.preset;
		onPresetChange();
	}
	activeRecommendationId.value = item.id;
	step.value = 2;
};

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

const selectAlgorithm = (id: number) => {
	form.algorithm = id;
	activeRecommendationId.value = '';
	onAlgorithmChange(id);
};

const selectDataset = (id: number) => {
	form.dataset = id;
};

const onAlgoCategoryChange = (category: string) => {
	selectedAlgoCategory.value = category;
	if (!form.algorithm) return;
	const algo = algorithms.value.find((a) => a.id === form.algorithm);
	if (!algo || normalizeAlgoCategory(algo.category) !== category) {
		form.algorithm = null;
		selectedAlgorithm.value = null;
		form.dataset = null;
		selectedDatasetTaskType.value = null;
		form.params = {};
	}
};

const onDatasetTaskTypeChange = (taskType: string) => {
	selectedDatasetTaskType.value = taskType;
	if (!form.dataset) return;
	const ds = compatibleDatasets.value.find((d) => d.id === form.dataset);
	if (!ds || (ds.task_type || 'other') !== taskType) {
		form.dataset = null;
	}
};

const syncPickerCategoriesFromSelection = () => {
	if (selectedAlgorithm.value) {
		selectedAlgoCategory.value = normalizeAlgoCategory(selectedAlgorithm.value.category);
	}
	if (form.dataset) {
		const ds = compatibleDatasets.value.find((d) => d.id === form.dataset);
		if (ds) selectedDatasetTaskType.value = ds.task_type || 'other';
	}
};

const onAlgorithmChange = (id: number) => {
	selectedAlgorithm.value = algorithms.value.find((a) => a.id === id) || null;
	preset.value = 'quick';
	fillParamsFromAlgorithm();
	onPresetChange();
	if (form.dataset && !compatibleDatasets.value.some((d) => d.id === form.dataset)) {
		form.dataset = null;
		selectedDatasetTaskType.value = null;
	} else if (
		selectedDatasetTaskType.value &&
		form.dataset &&
		!filteredCompatibleDatasets.value.some((d) => d.id === form.dataset)
	) {
		form.dataset = null;
	}
	if (!compatibleDatasets.value.length) {
		selectedDatasetTaskType.value = null;
	}
	formRef.value?.clearValidate();
};

const nextStep = async () => {
	if (step.value === 0 && form.algorithm && !compatibleDatasets.value.length) {
		ElMessage.warning('当前算法无兼容数据集，请更换算法');
		return;
	}
	if (step.value === 2 && formRef.value) {
		try {
			await formRef.value.validate();
		} catch (e) {
			return;
		}
	}
	if (canNext.value) {
		if (step.value === 0) syncPickerCategoriesFromSelection();
		step.value += 1;
	}
};

const prevStep = () => {
	if (step.value > 0) step.value -= 1;
};

const applyPreset = (preset?: CreateTaskPreset) => {
	if (!preset) {
		step.value = 0;
		return;
	}

	let resolvedStep = preset.initialStep ?? 0;

	if (preset.algorithmId) {
		const algo = algorithms.value.find((a) => a.id === preset.algorithmId);
		if (algo) {
			selectAlgorithm(algo.id);
			resolvedStep = preset.initialStep ?? 1;
		}
	} else if (preset.algorithmCode) {
		const algo = algorithms.value.find((a) => a.code === preset.algorithmCode);
		if (algo) {
			selectAlgorithm(algo.id);
			resolvedStep = preset.initialStep ?? 1;
		}
	}

	if (preset.datasetId) {
		const dataset = allDatasets.value.find((d) => d.id === preset.datasetId);
		if (dataset) {
			if (form.algorithm && compatibleDatasets.value.some((d) => d.id === dataset.id)) {
				form.dataset = dataset.id;
				resolvedStep = Math.max(resolvedStep, 1);
			} else if (!form.algorithm) {
				form.dataset = dataset.id;
			}
		}
	} else if (preset.datasetCode) {
		const dataset = allDatasets.value.find((d) => d.code === preset.datasetCode);
		if (dataset) {
			if (form.algorithm && compatibleDatasets.value.some((d) => d.id === dataset.id)) {
				form.dataset = dataset.id;
				resolvedStep = Math.max(resolvedStep, 1);
			} else if (!form.algorithm) {
				form.dataset = dataset.id;
			}
		}
	}

	step.value = Math.min(Math.max(resolvedStep, 0), 3);
	syncPickerCategoriesFromSelection();
};

const open = async (preset?: CreateTaskPreset) => {
	resetForm();
	visible.value = true;
	const [algoRes, dsRes]: any = await Promise.all([GetAlgorithms(), GetDatasets()]);
	algorithms.value = (algoRes.data || []).filter((a: any) => a.status);
	allDatasets.value = (dsRes.data || []).filter((d: any) => d.status);
	applyPreset(preset);
};

const resetForm = () => {
	form.task_name = '';
	form.algorithm = null;
	form.dataset = null;
	form.params = {};
	selectedAlgorithm.value = null;
	selectedAlgoCategory.value = null;
	selectedDatasetTaskType.value = null;
	preset.value = 'quick';
	activeRecommendationId.value = '';
	step.value = 0;
};

const onClose = () => {
	resetForm();
	emit('closed');
};

const submit = async () => {
	if (!form.algorithm || !form.dataset) {
		ElMessage.warning('请完整选择算法与数据集');
		return;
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
		// 后端校验失败已由拦截器提示
	} finally {
		submitting.value = false;
	}
};

defineExpose({ open });
</script>

<style scoped lang="scss">
@import '../shared/nasTheme.scss';

.create-steps {
	margin-bottom: 20px;
}

.step-body {
	min-height: 280px;
}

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

.nas-create-params-form {
	:deep(.el-form-item__label) {
		white-space: nowrap;
	}

	:deep(.el-select .el-select__wrapper) {
		text-align: center;
	}

	:deep(.el-select .el-select__selection) {
		justify-content: center;
	}

	:deep(.el-select .el-select__selected-item) {
		justify-content: center;
		flex: 1;
		text-align: center;
	}
}

.create-picker {
	display: flex;
	flex-direction: column;
	gap: 12px;

	&__categories {
		display: flex;
		align-items: flex-start;
		gap: 10px;
		flex-wrap: wrap;
	}

	&__label {
		flex-shrink: 0;
		font-size: 13px;
		font-weight: 600;
		color: var(--el-color-success);
		line-height: 28px;
		min-width: 64px;
	}

	&__tags {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		flex: 1;
	}

	&__tag {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		padding: 4px 12px;
		border: 1px solid var(--el-border-color);
		border-radius: 4px;
		background: var(--el-fill-color-blank);
		color: var(--el-color-primary);
		font-size: 13px;
		cursor: pointer;
		transition: all 0.15s ease;

		&:hover {
			border-color: var(--el-color-primary-light-5);
			background: var(--el-color-primary-light-9);
		}

		&--active {
			background: var(--el-fill-color);
			border-color: var(--el-border-color-darker);
			color: var(--el-text-color-primary);
			box-shadow: inset 0 0 0 1px var(--el-border-color);
		}

		&--dataset {
			color: var(--el-color-warning-dark-2);
		}
	}

	&__tag-count {
		font-size: 11px;
		color: var(--el-text-color-secondary);
	}

	&__panel {
		border: 1px solid var(--el-border-color-lighter);
		border-radius: 10px;
		padding: 12px 14px;
		background: var(--el-bg-color);
		min-height: 160px;
	}

	&__panel-head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 10px;
	}

	&__panel-title {
		font-size: 14px;
		font-weight: 600;
		color: var(--el-color-primary);

		&--dataset {
			color: var(--el-color-warning-dark-2);
		}
	}

	&__panel-count {
		font-size: 12px;
		color: var(--el-text-color-secondary);
	}

	&__hint {
		padding: 24px 8px;
		text-align: center;
		font-size: 13px;
		color: var(--el-text-color-secondary);
	}
}

.nas-dataset-pick-grid {
	display: grid;
	grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
	gap: 12px;
}

.nas-dataset-pick-card {
	border: 1px solid var(--el-border-color);
	border-radius: 10px;
	padding: 14px;
	cursor: pointer;
	transition: all 0.2s ease;

	&:hover {
		border-color: var(--el-color-warning-light-3);
		background: var(--el-color-warning-light-9);
	}

	&--selected {
		border-color: var(--el-color-warning);
		background: var(--el-color-warning-light-9);
		box-shadow: 0 0 0 1px var(--el-color-warning-light-5);
	}

	&__name {
		font-weight: 600;
		margin-bottom: 6px;
	}

	&__meta {
		font-size: 12px;
		color: var(--el-text-color-regular);
		margin-bottom: 4px;
	}

	&__code {
		font-size: 11px;
		color: var(--el-text-color-secondary);
	}
}

.recommend-section {
	margin-bottom: 16px;

	&__head {
		display: flex;
		align-items: baseline;
		gap: 10px;
		margin-bottom: 10px;
	}

	&__title {
		font-size: 14px;
		font-weight: 600;
		color: var(--el-text-color-primary);
	}

	&__hint {
		font-size: 12px;
		color: var(--el-text-color-secondary);
	}
}

.recommend-grid {
	display: grid;
	grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
	gap: 10px;
	margin-bottom: 14px;
}

.recommend-card {
	border: 1px solid var(--el-border-color-lighter);
	border-radius: 10px;
	padding: 12px;
	cursor: pointer;
	background: var(--el-bg-color);
	transition: all 0.2s ease;

	&:hover {
		border-color: var(--el-color-primary-light-5);
		box-shadow: 0 4px 14px rgba(0, 0, 0, 0.05);
	}

	&--active {
		border-color: var(--el-color-primary);
		background: var(--el-color-primary-light-9);
	}

	&__icon {
		font-size: 22px;
		margin-bottom: 6px;
	}

	&__title {
		font-size: 13px;
		font-weight: 700;
		margin-bottom: 2px;
	}

	&__subtitle {
		font-size: 12px;
		color: var(--el-color-primary);
		margin-bottom: 6px;
	}

	&__desc {
		font-size: 11px;
		line-height: 1.5;
		color: var(--el-text-color-secondary);
		min-height: 32px;
	}

	&__eta {
		margin-top: 8px;
		font-size: 11px;
		color: var(--el-text-color-placeholder);
	}
}
</style>
