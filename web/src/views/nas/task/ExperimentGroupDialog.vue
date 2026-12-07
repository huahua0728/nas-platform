<template>
	<el-dialog v-model="visible" title="创建实验组 (多 seed 批量搜索)" width="720px" destroy-on-close @close="onClose">
		<el-form label-width="110px">
			<el-form-item label="实验组名称" required>
				<el-input v-model="form.name" placeholder="如 DARTS-CIFAR10-3seeds" />
			</el-form-item>
			<el-form-item label="算法" required>
				<el-select v-model="form.algorithm" filterable placeholder="选择算法" style="width: 100%">
					<el-option v-for="a in algorithms" :key="a.id" :label="a.name" :value="a.id" />
				</el-select>
			</el-form-item>
			<el-form-item label="数据集" required>
				<el-select v-model="form.dataset" filterable placeholder="选择数据集" style="width: 100%">
					<el-option v-for="d in datasets" :key="d.id" :label="d.name" :value="d.id" />
				</el-select>
			</el-form-item>
			<el-form-item label="随机种子" required>
				<el-input v-model="seedsText" placeholder="逗号分隔, 如 1,2,3,42" />
			</el-form-item>
			<el-form-item label="搜索参数">
				<el-input v-model="paramsJson" type="textarea" :rows="4" placeholder='{"epochs":2,"device":"cpu"}' />
			</el-form-item>
			<el-form-item label="备注">
				<el-input v-model="form.notes" type="textarea" :rows="2" />
			</el-form-item>
		</el-form>
		<template v-if="summary">
			<el-divider content-position="left">实验组汇总</el-divider>
			<el-descriptions :column="2" border size="small">
				<el-descriptions-item label="状态">{{ summary.status }}</el-descriptions-item>
				<el-descriptions-item label="任务数">{{ summary.task_count }}</el-descriptions-item>
				<el-descriptions-item v-if="summary.eval_acc" label="重训 test acc">
					{{ summary.eval_acc.mean }} ± {{ summary.eval_acc.std }} (n={{ summary.eval_acc.n }})
				</el-descriptions-item>
			<el-descriptions-item v-if="summary.search_acc" label="搜索 val acc">
				{{ summary.search_acc.mean }} ± {{ summary.search_acc.std }}
			</el-descriptions-item>
			<el-descriptions-item v-else-if="summary.search_acc_is_proxy" label="搜索 val acc">
				零成本代理分数(非精度), 不参与精度统计
			</el-descriptions-item>
			</el-descriptions>

			<el-table v-if="summary.tasks?.length" :data="summary.tasks" border size="small" style="margin-top: 12px">
				<el-table-column prop="task_name" label="任务" min-width="160" show-overflow-tooltip />
				<el-table-column prop="seed" label="Seed" width="70" align="center" />
				<el-table-column prop="status" label="状态" width="90" align="center" />
			<el-table-column label="搜索 acc" width="120" align="center">
				<template #default="{ row }">
					{{ row.search_acc ?? '-' }}
					<span v-if="row.search_acc_is_proxy" style="color: #909399; font-size: 11px">(代理分数)</span>
				</template>
			</el-table-column>
				<el-table-column label="重训 acc" width="100" align="center">
					<template #default="{ row }">{{ row.eval_acc ?? '-' }}</template>
				</el-table-column>
			</el-table>
		</template>
		<template #footer>
			<el-button @click="visible = false">关闭</el-button>
			<el-button
				v-if="compareTaskIds.length >= 2"
				type="success"
				plain
				@click="compareGroup"
			>
				整组对比 ({{ compareTaskIds.length }})
			</el-button>
			<el-button type="primary" plain :loading="submitting" @click="createOnly">仅创建</el-button>
			<el-button type="primary" :loading="submitting" @click="createAndSubmit">创建并批量提交</el-button>
		</template>
	</el-dialog>
</template>

<script lang="ts" setup>
import { computed, ref, reactive } from 'vue';
import { ElMessage } from 'element-plus';
import { GetAll as GetAlgorithms } from '../algorithm/api';
import { GetAll as GetDatasets } from '../dataset/api';
import { BatchSubmitExperiment, CreateExperiment, GetExperimentSummary } from './api';

const emit = defineEmits<{ success: []; closed: []; compare: [number[]] }>();

const visible = ref(false);
const submitting = ref(false);
const algorithms = ref<any[]>([]);
const datasets = ref<any[]>([]);
const seedsText = ref('1,2,3');
const paramsJson = ref('{"epochs": 2, "device": "cpu", "max_batches": 2}');
const summary = ref<any>(null);
const form = reactive({
	name: '',
	algorithm: null as number | null,
	dataset: null as number | null,
	notes: '',
});

const compareTaskIds = computed(() =>
	(summary.value?.tasks || [])
		.map((row: { task_id?: number }) => row.task_id)
		.filter((id: number | undefined): id is number => id != null && id > 0),
);

const parseSeeds = () =>
	seedsText.value
		.split(/[,，\s]+/)
		.map((s) => parseInt(s.trim(), 10))
		.filter((n) => !Number.isNaN(n));

const parseParams = () => {
	try {
		return JSON.parse(paramsJson.value || '{}');
	} catch {
		throw new Error('搜索参数 JSON 格式错误');
	}
};

const reset = () => {
	summary.value = null;
	form.name = '';
	form.algorithm = null;
	form.dataset = null;
	form.notes = '';
	seedsText.value = '1,2,3';
};

const onClose = () => {
	reset();
	emit('closed');
};

const open = async () => {
	reset();
	visible.value = true;
	const [algoRes, dsRes]: any[] = await Promise.all([GetAlgorithms(), GetDatasets()]);
	algorithms.value = algoRes.data || [];
	datasets.value = dsRes.data || [];
};

const buildPayload = () => {
	const seeds = parseSeeds();
	if (!seeds.length) throw new Error('请填写至少一个 seed');
	if (!form.name || !form.algorithm || !form.dataset) throw new Error('请填写名称、算法和数据集');
	return {
		name: form.name,
		algorithm: form.algorithm,
		dataset: form.dataset,
		seeds,
		params: parseParams(),
		notes: form.notes,
	};
};

const loadSummary = async (groupId: number) => {
	const sumRes: any = await GetExperimentSummary(groupId);
	summary.value = sumRes.data;
};

const createOnly = async () => {
	submitting.value = true;
	try {
		const payload = buildPayload();
		const res: any = await CreateExperiment(payload);
		const groupId = res.data?.id;
		ElMessage.success(res.msg || '实验组已创建');
		if (groupId) await loadSummary(groupId);
		emit('success');
	} catch (e: any) {
		ElMessage.error(e.message || '创建失败');
	} finally {
		submitting.value = false;
	}
};

const createAndSubmit = async () => {
	submitting.value = true;
	try {
		const payload = buildPayload();
		const createRes: any = await CreateExperiment(payload);
		const groupId = createRes.data?.id;
		if (!groupId) throw new Error('创建实验组失败');
		const submitRes: any = await BatchSubmitExperiment(groupId);
		ElMessage.success(submitRes.msg || '已批量提交');
		await loadSummary(groupId);
		emit('success');
	} catch (e: any) {
		ElMessage.error(e.message || '提交失败');
	} finally {
		submitting.value = false;
	}
};

const compareGroup = () => {
	if (compareTaskIds.value.length < 2) {
		ElMessage.warning('至少需要 2 个任务才能对比');
		return;
	}
	emit('compare', compareTaskIds.value);
	visible.value = false;
};

defineExpose({ open });
</script>
