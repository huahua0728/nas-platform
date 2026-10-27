<template>
	<fs-page class="nas-page">
		<ResourceStatusBar
			:health="healthInfo"
			:worker="workerStatus"
			:status-hint="statusHint"
			:status-level="statusLevel"
		/>

		<SelectionGuidePanel
			:rows="guideRows"
			:loading="guideLoading"
			title="算法选型助手"
			description="对比各类 NAS 算法的兼容数据集、历史最佳精度与搜索成本, 快速选定实验方案"
			@create-task="onGuideCreateTask"
			@view-task="onGuideViewTask"
		/>

		<NasGalleryToolbar v-model:view-mode="viewMode">
			<template #filters>
				<el-input
					v-model="filterKeyword"
					placeholder="搜索算法名称/标识"
					clearable
					style="width: 220px"
					@keyup.enter="applyFilters"
				/>
				<el-select v-model="filterCategory" placeholder="算法类别" clearable style="width: 140px">
					<el-option
						v-for="item in ALGORITHM_CATEGORY_OPTIONS"
						:key="item.value"
						:label="item.label"
						:value="item.value"
					/>
				</el-select>
				<el-select v-model="filterStatus" placeholder="状态" clearable style="width: 120px">
					<el-option v-for="item in ALGORITHM_STATUS_DICT" :key="String(item.value)" :label="item.label" :value="item.value" />
				</el-select>
				<el-button type="primary" @click="applyFilters">
					<el-icon><Search /></el-icon>
					查询
				</el-button>
				<el-button @click="resetFilters">
					<el-icon><RefreshLeft /></el-icon>
					重置
				</el-button>
			</template>
			<template #actions>
				<el-button v-if="viewMode === 'card'" type="primary" @click="openAdd">新增算法</el-button>
				<el-button link @click="refreshAll">刷新</el-button>
			</template>
		</NasGalleryToolbar>

		<fs-crud
			ref="crudRef"
			v-bind="crudBinding"
			:custom-class="viewMode === 'card' ? 'nas-crud--table-collapsed' : ''"
		></fs-crud>

		<div v-show="viewMode === 'card'" class="nas-card-view">
			<div v-loading="!cardLoaded" class="nas-card-view__body">
				<template v-if="cardLoaded">
					<EmptyGuide
						v-if="!filteredCardRows.length && !hasActiveFilters"
						title="还没有注册算法"
						description="算法库是 NAS 实验的起点。可先浏览内置算法, 或注册自定义算法后再创建任务。"
						primary-text="新增算法"
						secondary-text="去创建任务"
						@primary="openAdd"
						@secondary="goCreateTask"
					/>
					<AlgorithmCardGrid
						v-else
						:rows="filteredCardRows"
						:datasets="datasets"
						@view="openView"
						@edit="openEdit"
						@create-task="onCreateTask"
					/>
				</template>
			</div>
			<div v-if="cardTotal" class="nas-card-view__footer">
				<span class="nas-card-view__total">共 {{ filteredCardRows.length }} 条</span>
			</div>
		</div>
	</fs-page>
</template>

<script lang="ts" setup name="nasAlgorithm">
import { computed, onMounted, ref, watch } from 'vue';
import { RefreshLeft, Search } from '@element-plus/icons-vue';
import { useRouter } from 'vue-router';
import { useFs } from '@fast-crud/fast-crud';
import { createCrudOptions } from './crud';
import { GetAll } from './api';
import { GetAll as GetDatasets } from '../dataset/api';
import { GetList as GetTasks } from '../task/api';
import AlgorithmCardGrid from './AlgorithmCardGrid.vue';
import ResourceStatusBar from '../shared/ResourceStatusBar.vue';
import NasGalleryToolbar from '../shared/NasGalleryToolbar.vue';
import EmptyGuide from '../shared/EmptyGuide.vue';
import SelectionGuidePanel from '../shared/SelectionGuidePanel.vue';
import { ALGORITHM_CATEGORY_OPTIONS } from '../shared/statusStyle';
import { useResourceStatus } from '../shared/useResourceStatus';
import { buildAlgorithmGuideRows } from '../shared/selectionGuide';
import { buildCreateRoutePreset } from '../task/taskRouteQuery';

const router = useRouter();
const VIEW_MODE_KEY = 'nas-algorithm-view-mode';
const ALGORITHM_STATUS_DICT = [
	{ value: true, label: '启用' },
	{ value: false, label: '停用' },
] as const;
const viewMode = ref<'table' | 'card'>((localStorage.getItem(VIEW_MODE_KEY) as 'table' | 'card') || 'card');
const cardRows = ref<any[]>([]);
const cardTotal = ref(0);
const cardLoaded = ref(false);
const datasets = ref<any[]>([]);
const guideRows = ref<any[]>([]);
const guideLoading = ref(false);
const filterKeyword = ref('');
const filterCategory = ref('');
const filterStatus = ref<boolean | ''>('');
const appliedKeyword = ref('');
const appliedCategory = ref('');
const appliedStatus = ref<boolean | ''>('');

const { healthInfo, workerStatus, statusHint, statusLevel, refresh: refreshResource } = useResourceStatus();

const { crudBinding, crudRef, crudExpose } = useFs({ createCrudOptions });

const hasActiveFilters = computed(
	() => !!appliedKeyword.value.trim() || !!appliedCategory.value || appliedStatus.value !== '',
);

const guideHintByCode = computed(() => {
	const map = new Map<string, string>();
	for (const row of guideRows.value) {
		if (row.recommendationHint) map.set(row.code, row.recommendationHint);
	}
	return map;
});

const filteredCardRows = computed(() => {
	let list = cardRows.value.map((row) => ({
		...row,
		recommendationHint: guideHintByCode.value.get(row.code),
	}));
	const kw = appliedKeyword.value.trim().toLowerCase();
	if (kw) {
		list = list.filter(
			(r) => (r.name || '').toLowerCase().includes(kw) || (r.code || '').toLowerCase().includes(kw),
		);
	}
	if (appliedCategory.value) {
		list = list.filter((r) => r.category === appliedCategory.value);
	}
	if (appliedStatus.value !== '') {
		list = list.filter((r) => r.status === appliedStatus.value);
	}
	return list;
});

const syncTableSearch = () => {
	crudExpose.setSearchFormData({
		form: {
			keyword: filterKeyword.value.trim() || undefined,
			category: filterCategory.value || undefined,
			status: filterStatus.value !== '' ? filterStatus.value : undefined,
		},
	});
};

const applyFilters = () => {
	appliedKeyword.value = filterKeyword.value;
	appliedCategory.value = filterCategory.value;
	appliedStatus.value = filterStatus.value;
	if (viewMode.value === 'table') {
		syncTableSearch();
		crudExpose.doSearch({ goFirstPage: true });
	}
};

const resetFilters = () => {
	filterKeyword.value = '';
	filterCategory.value = '';
	filterStatus.value = '';
	appliedKeyword.value = '';
	appliedCategory.value = '';
	appliedStatus.value = '';
	if (viewMode.value === 'table') {
		syncTableSearch();
		crudExpose.doSearch({ goFirstPage: true });
	}
};

const loadGuideData = async () => {
	guideLoading.value = true;
	try {
		const [algoRes, dsRes, taskRes]: any[] = await Promise.all([
			GetAll(),
			GetDatasets(),
			GetTasks({ status: 'success', limit: 200 } as any),
		]);
		datasets.value = dsRes.data || [];
		guideRows.value = buildAlgorithmGuideRows(algoRes.data || [], datasets.value, taskRes.data || []);
	} finally {
		guideLoading.value = false;
	}
};

const loadCardRows = async (options?: { silent?: boolean }) => {
	if (!options?.silent) cardLoaded.value = false;
	try {
		const res: any = await GetAll();
		cardRows.value = res.data || [];
		cardTotal.value = cardRows.value.length;
		if (!datasets.value.length) {
			const dsRes: any = await GetDatasets();
			datasets.value = dsRes.data || [];
		}
	} finally {
		cardLoaded.value = true;
	}
};

const openAdd = () => crudExpose.openAdd({});
const openEdit = (row: any) => crudExpose.openEdit({ row });
const openView = (row: any) => crudExpose.openView({ row });

const goCreateTask = () => {
	router.push({ path: '/nasTask', query: { action: 'create' } });
};

const onCreateTask = (row: any) => {
	if (row.status === false) return;
	router.push({
		path: '/nasTask',
		query: buildCreateRoutePreset({ algorithmCode: row.code }),
	});
};

const onGuideCreateTask = (algorithmCode: string) => {
	router.push({
		path: '/nasTask',
		query: buildCreateRoutePreset({ algorithmCode }),
	});
};

const onGuideViewTask = (taskId: number | null) => {
	if (!taskId) return;
	router.push({
		path: '/nasTask',
		query: { taskId: String(taskId), drawer: 'detail' },
	});
};

const refreshAll = async () => {
	crudExpose.doRefresh();
	await loadGuideData();
	if (viewMode.value === 'card') {
		await loadCardRows();
	}
	await refreshResource();
};

watch(viewMode, (mode) => {
	localStorage.setItem(VIEW_MODE_KEY, mode);
	if (mode === 'card') loadCardRows();
});

onMounted(async () => {
	crudExpose.doRefresh();
	await loadGuideData();
	if (viewMode.value === 'card') {
		await loadCardRows();
	} else {
		cardLoaded.value = true;
	}
});
</script>

<style scoped lang="scss">
@import '../shared/nasTheme.scss';
</style>
