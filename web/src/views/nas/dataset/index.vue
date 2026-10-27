<template>
	<fs-page class="nas-page">
		<ResourceStatusBar
			:health="healthInfo"
			:worker="workerStatus"
			:status-hint="statusHint"
			:status-level="statusLevel"
		/>

		<NasGalleryToolbar v-model:view-mode="viewMode">
			<template #filters>
				<el-input
					v-model="filterKeyword"
					placeholder="搜索数据集名称/标识"
					clearable
					style="width: 220px"
					@keyup.enter="applyFilters"
				/>
				<el-select v-model="filterSourceType" placeholder="数据来源" clearable style="width: 140px">
					<el-option v-for="item in DATA_SOURCE_DICT" :key="item.value" :label="item.label" :value="item.value" />
				</el-select>
				<el-select v-model="filterTaskType" placeholder="任务类型" clearable style="width: 130px">
					<el-option v-for="item in DATASET_TASK_TYPE_DICT" :key="item.value" :label="item.label" :value="item.value" />
				</el-select>
				<el-select v-model="filterStatus" placeholder="状态" clearable style="width: 120px">
					<el-option v-for="item in DATASET_STATUS_DICT" :key="String(item.value)" :label="item.label" :value="item.value" />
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
				<el-button v-if="viewMode === 'card'" type="primary" @click="openAdd">新增数据集</el-button>
				<el-button link @click="refreshAll">刷新</el-button>
			</template>
		</NasGalleryToolbar>

		<fs-crud
			ref="crudRef"
			v-bind="crudBinding"
			:custom-class="viewMode === 'card' ? 'nas-crud--table-collapsed' : ''"
		>
			<template #cell_name="{ row }">
				<span :class="datasetNameClass(row.data_source_type)" :title="row.data_source_label || ''">
					{{ row.name }}
				</span>
			</template>
		</fs-crud>

		<div v-show="viewMode === 'card'" class="nas-card-view">
			<div v-loading="!cardLoaded" class="nas-card-view__body">
				<template v-if="cardLoaded">
					<EmptyGuide
						v-if="!filteredCardRows.length && !hasActiveFilters"
						title="还没有注册数据集"
						description="数据集决定 NAS 搜索的任务类型与输入规模。可先使用内置数据集, 或注册本地/自定义数据集后再创建任务。"
						primary-text="新增数据集"
						secondary-text="去创建任务"
						@primary="openAdd"
						@secondary="goCreateTask"
					/>
					<DatasetCardGrid
						v-else
						:rows="filteredCardRows"
						:algorithms="algorithms"
						@view="openView"
						@edit="openEdit"
						@delete="handleDelete"
					/>
				</template>
			</div>
			<div v-if="cardTotal" class="nas-card-view__footer">
				<span class="nas-card-view__total">共 {{ filteredCardRows.length }} 条</span>
			</div>
		</div>
	</fs-page>
</template>

<script lang="ts" setup name="nasDataset">
import { computed, onMounted, ref, watch } from 'vue';
import { RefreshLeft, Search } from '@element-plus/icons-vue';
import { ElMessage, ElMessageBox } from 'element-plus';
import { useRouter } from 'vue-router';
import { useFs } from '@fast-crud/fast-crud';
import { createCrudOptions } from './crud';
import { DelObj, GetAll } from './api';
import { GetAll as GetAlgorithms } from '../algorithm/api';
import { datasetNameClass, DATA_SOURCE_DICT } from './dataSource';
import DatasetCardGrid from './DatasetCardGrid.vue';
import ResourceStatusBar from '../shared/ResourceStatusBar.vue';
import NasGalleryToolbar from '../shared/NasGalleryToolbar.vue';
import EmptyGuide from '../shared/EmptyGuide.vue';
import { useResourceStatus } from '../shared/useResourceStatus';
const router = useRouter();
const VIEW_MODE_KEY = 'nas-dataset-view-mode';
const DATASET_STATUS_DICT = [
	{ value: true, label: '启用' },
	{ value: false, label: '停用' },
] as const;
const DATASET_TASK_TYPE_DICT = [
	{ value: 'classification', label: '图像分类' },
	{ value: 'detection', label: '目标检测' },
	{ value: 'segmentation', label: '图像分割' },
	{ value: 'other', label: '其他' },
] as const;
const viewMode = ref<'table' | 'card'>((localStorage.getItem(VIEW_MODE_KEY) as 'table' | 'card') || 'card');
const cardRows = ref<any[]>([]);
const cardTotal = ref(0);
const cardLoaded = ref(false);
const algorithms = ref<any[]>([]);
const filterKeyword = ref('');
const filterSourceType = ref('');
const filterTaskType = ref('');
const filterStatus = ref<boolean | ''>('');
const appliedKeyword = ref('');
const appliedSourceType = ref('');
const appliedTaskType = ref('');
const appliedStatus = ref<boolean | ''>('');

const { healthInfo, workerStatus, statusHint, statusLevel, refresh: refreshResource } = useResourceStatus();

const { crudBinding, crudRef, crudExpose } = useFs({ createCrudOptions });

const hasActiveFilters = computed(
	() =>
		!!appliedKeyword.value.trim() ||
		!!appliedSourceType.value ||
		!!appliedTaskType.value ||
		appliedStatus.value !== '',
);

const filteredCardRows = computed(() => {
	let list = cardRows.value;
	const kw = appliedKeyword.value.trim().toLowerCase();
	if (kw) {
		list = list.filter(
			(r) => (r.name || '').toLowerCase().includes(kw) || (r.code || '').toLowerCase().includes(kw),
		);
	}
	if (appliedSourceType.value) {
		list = list.filter((r) => r.data_source_type === appliedSourceType.value);
	}
	if (appliedTaskType.value) {
		list = list.filter((r) => r.task_type === appliedTaskType.value);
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
			data_source_type: filterSourceType.value || undefined,
			task_type: filterTaskType.value || undefined,
			status: filterStatus.value !== '' ? filterStatus.value : undefined,
		},
	});
};

const applyFilters = () => {
	appliedKeyword.value = filterKeyword.value;
	appliedSourceType.value = filterSourceType.value;
	appliedTaskType.value = filterTaskType.value;
	appliedStatus.value = filterStatus.value;
	if (viewMode.value === 'table') {
		syncTableSearch();
		crudExpose.doSearch({ goFirstPage: true });
	}
};

const resetFilters = () => {
	filterKeyword.value = '';
	filterSourceType.value = '';
	filterTaskType.value = '';
	filterStatus.value = '';
	appliedKeyword.value = '';
	appliedSourceType.value = '';
	appliedTaskType.value = '';
	appliedStatus.value = '';
	if (viewMode.value === 'table') {
		syncTableSearch();
		crudExpose.doSearch({ goFirstPage: true });
	}
};

const loadAlgorithms = async () => {
	const res: any = await GetAlgorithms();
	algorithms.value = res.data || [];
};

const loadCardRows = async (options?: { silent?: boolean }) => {
	if (!options?.silent) cardLoaded.value = false;
	try {
		const res: any = await GetAll();
		cardRows.value = res.data || [];
		cardTotal.value = cardRows.value.length;
		if (!algorithms.value.length) await loadAlgorithms();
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

const handleDelete = async (row: any) => {
	const name = row?.name || row?.code || '该数据集';
	try {
		await ElMessageBox.confirm(`确定删除数据集「${name}」吗？删除后不可恢复。`, '确认删除', {
			type: 'warning',
			confirmButtonText: '确认',
			cancelButtonText: '取消',
		});
		await DelObj(row.id);
		ElMessage.success('删除成功');
		await refreshAll();
	} catch {
		// 用户取消或请求失败
	}
};

const refreshAll = async () => {
	crudExpose.doRefresh();
	await loadAlgorithms();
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
	await loadAlgorithms();
	if (viewMode.value === 'card') {
		await loadCardRows();
	} else {
		cardLoaded.value = true;
	}
});
</script>

<style scoped lang="scss">
@import '../shared/nasTheme.scss';

.nas-dataset-name--manual-path {
	color: var(--el-color-warning);
	font-weight: 600;
}

.nas-dataset-name--manual-download {
	color: var(--el-color-danger);
	font-weight: 600;
}
</style>
