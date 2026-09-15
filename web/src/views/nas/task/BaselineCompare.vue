<template>
	<template v-if="loading">
		<el-divider content-position="left">Baseline 对比 (同数据集)</el-divider>
		<div v-loading="true" class="baseline-loading" />
	</template>
	<template v-else-if="error">
		<el-divider content-position="left">Baseline 对比 (同数据集)</el-divider>
		<el-alert type="error" :closable="false" show-icon :title="error" />
	</template>
	<template v-else-if="data && data.supported === false">
		<el-divider content-position="left">Baseline 对比</el-divider>
		<el-alert type="info" :closable="false" show-icon :title="data.message || '该算法未配置 baseline 对端'" />
	</template>
	<template v-else-if="data?.supported">
		<el-divider content-position="left">Baseline 对比 (同数据集)</el-divider>
		<p class="compare-hint">
			对比 {{ data.dataset_name }} 上 {{ data.current_algorithm_name }} 与 {{ data.peer_algorithm_name }} 的成功任务。
			<span class="muted">搜索精度为验证集(超网/共享权重); 重训精度为测试集(主结论)。</span>
		</p>
		<el-alert
			v-if="data.fairness_note"
			:type="data.preset_matched ? 'success' : 'warning'"
			:closable="false"
			show-icon
			class="fairness-alert"
			:title="data.fairness_note"
		/>
		<el-table :data="rows" size="small" border stripe>
			<el-table-column prop="algorithm_name" label="算法" min-width="100" />
			<el-table-column label="参数档位" min-width="90" align="center">
				<template #default="{ row }">{{ row.search_preset || '-' }}</template>
			</el-table-column>
			<el-table-column prop="search_best_acc" label="搜索 val acc(%)" min-width="120">
				<template #default="{ row }">{{ fmt(row.search_best_acc) }}</template>
			</el-table-column>
			<el-table-column prop="eval_best_acc" label="重训 test acc(%)" min-width="130">
				<template #default="{ row }">{{ fmt(row.eval_best_acc) }}</template>
			</el-table-column>
			<el-table-column prop="params_m" label="参数量(M)" min-width="90">
				<template #default="{ row }">{{ fmt(row.params_m) }}</template>
			</el-table-column>
			<el-table-column prop="duration_s" label="耗时(s)" min-width="80">
				<template #default="{ row }">{{ fmt(row.duration_s) }}</template>
			</el-table-column>
			<el-table-column prop="task_name" label="任务" min-width="140" show-overflow-tooltip />
		</el-table>
		<p v-if="!data.peer" class="peer-missing">
			暂无同数据集的 {{ peerLabel }} 成功任务, 可先创建并跑完后再对比。
		</p>
	</template>
</template>

<script lang="ts" setup>
import { ref, computed, watch } from 'vue';
import { GetBaselineCompare } from './api';
import type { BaselineCompareResponse } from './types';

const props = defineProps<{ taskId?: number | null }>();

const loading = ref(false);
const error = ref('');
const data = ref<BaselineCompareResponse | null>(null);

const peerLabel = computed(
	() => data.value?.peer_algorithm_name || data.value?.peer_algorithm_code || '对端算法',
);

const rows = computed(() => {
	if (!data.value?.supported) return [];
	const list = [];
	if (data.value.current) list.push({ ...data.value.current, _role: 'current' });
	if (data.value.peer) list.push({ ...data.value.peer, _role: 'peer' });
	return list;
});

const fmt = (v: unknown) => (v == null || v === '' ? '-' : v);

const refresh = async () => {
	if (!props.taskId) {
		data.value = null;
		error.value = '';
		return;
	}
	loading.value = true;
	error.value = '';
	try {
		const res = await GetBaselineCompare(props.taskId);
		data.value = res.data || null;
	} catch (e: any) {
		data.value = null;
		error.value = e?.message || '加载 baseline 对比失败';
	} finally {
		loading.value = false;
	}
};

watch(() => props.taskId, () => refresh(), { immediate: true });

defineExpose({ refresh, data });
</script>

<style scoped>
.compare-hint {
	color: #606266;
	font-size: 12px;
	margin: 0 0 10px;
	line-height: 1.5;
}
.muted {
	color: #909399;
}
.fairness-alert {
	margin-bottom: 10px;
}
.baseline-loading {
	min-height: 80px;
}
.peer-missing {
	margin-top: 10px;
	color: #909399;
	font-size: 12px;
}
</style>
