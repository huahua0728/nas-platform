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
					v-model="filterTaskName"
					placeholder="搜索任务名称"
					clearable
					style="width: 200px"
					@keyup.enter="applyFilters"
					@clear="applyFilters"
				/>
				<el-select v-model="filterStatus" placeholder="状态" clearable style="width: 120px" @change="applyFilters">
					<el-option v-for="item in TASK_STATUS_DICT" :key="item.value" :label="item.label" :value="item.value" />
				</el-select>
				<el-select
					v-model="filterAlgorithm"
					placeholder="算法"
					clearable
					filterable
					style="width: 160px"
					@change="applyFilters"
				>
					<el-option v-for="item in algorithmOptions" :key="item.code" :label="item.name" :value="item.code" />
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
				<el-button type="primary" @click="openCreate">创建 NAS 任务</el-button>
				<el-button type="success" @click="openCompare()">结果对比</el-button>
				<el-button type="warning" @click="openExperiment">实验组</el-button>
				<el-button link type="primary" @click="handleRecover">恢复僵尸任务</el-button>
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
						v-if="!cardTotal && !hasActiveFilters"
						title="还没有 NAS 实验"
						description="建议从 CIFAR-10 + DARTS quick 档开始, 快速验证平台链路。创建后可在卡片视图实时查看进度。"
						primary-text="创建第一个任务"
						secondary-text="查看算法库"
						@primary="openCreate"
						@secondary="router.push('/nasAlgorithm')"
					/>
					<TaskCardGrid
						v-else
						:rows="cardRows"
						@detail="(row) => openDetail(row)"
						@log="(row) => openLog(row)"
						@retrain="openRetrain"
						@compare="(row) => openCompare([row.id])"
						@submit="handleCardSubmit"
						@cancel="handleCardCancel"
						@delete="handleCardDelete"
					/>
				</template>
			</div>
			<div v-if="cardTotal" class="nas-card-view__footer">
				<el-pagination
					v-model:current-page="cardPage"
					v-model:page-size="cardPageSize"
					:total="cardTotal"
					layout="total, prev, pager, next"
					@current-change="loadCardRows"
					@size-change="onCardPageSizeChange"
				/>
			</div>
		</div>

		<CreateTask ref="createTaskRef" @success="onCreateSuccess" @closed="onActionDialogClosed" />
		<RetrainDialog ref="retrainRef" @success="onRetrainSuccess" />
		<Detail ref="detailRef" @refresh="onDetailRefresh" @closed="onDetailClosed" />
		<LogViewer ref="logViewerRef" @closed="onLogClosed" />
		<Compare ref="compareRef" @closed="onCompareClosed" />
		<ExperimentGroupDialog ref="experimentRef" @success="refreshAll" @compare="openCompare" @closed="onActionDialogClosed" />
	</fs-page>
</template>

<script lang="ts" setup name="nasTask">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { RefreshLeft, Search } from '@element-plus/icons-vue';
import { useRoute, useRouter } from 'vue-router';
import { useFs } from '@fast-crud/fast-crud';
import { createCrudOptions } from './crud';
import { GetActiveCount, GetList, GetObj, GetPlatformHealth, GetWorkerStatus } from './api';
import { GetAll as GetAlgorithms } from '../algorithm/api';
import { mergeTaskRowPatch, refreshTaskRowsByIds, resolveRowRefreshIds } from './rowRefresh';
import { useNasTaskStream } from '../shared/useNasTaskStream';
import { TASK_STATUS_DICT } from '../shared/statusStyle';
import ResourceStatusBar from '../shared/ResourceStatusBar.vue';
import NasGalleryToolbar from '../shared/NasGalleryToolbar.vue';
import CreateTask from './CreateTask.vue';
import RetrainDialog from './RetrainDialog.vue';
import Detail from './Detail.vue';
import LogViewer from './LogViewer.vue';
import Compare from './Compare.vue';
import ExperimentGroupDialog from './ExperimentGroupDialog.vue';
import TaskCardGrid from './TaskCardGrid.vue';
import EmptyGuide from '../shared/EmptyGuide.vue';
import { cancelTask, deleteTask, recoverZombieTasks, submitTask } from './taskActions';
import mittBus from '/@/utils/mitt';
import {
	buildListQueryParams,
	buildTagsViewUrl,
	clearDrawerRouteQuery,
	isEphemeralRouteQuery,
	locationQueryToRecord,
	mergeTaskRouteQuery,
	parseTaskRouteQuery,
	queryStr,
} from './taskRouteQuery';
import type { NasTask } from './types';

const VIEW_MODE_KEY = 'nas-task-view-mode';
const route = useRoute();
const router = useRouter();
const createTaskRef = ref();
const retrainRef = ref();
const detailRef = ref();
const logViewerRef = ref();
const compareRef = ref();
const experimentRef = ref();

const filterTaskName = ref('');
const filterStatus = ref('');
const filterAlgorithm = ref('');
const algorithmOptions = ref<Array<{ code: string; name: string }>>([]);

const viewMode = ref<'table' | 'card'>((localStorage.getItem(VIEW_MODE_KEY) as 'table' | 'card') || 'table');
const cardRows = ref<NasTask[]>([]);
const cardPage = ref(1);
const cardPageSize = ref(24);
const cardTotal = ref(0);
const cardLoaded = ref(false);

const hasActiveFilters = computed(
	() => !!filterTaskName.value.trim() || !!filterStatus.value || !!filterAlgorithm.value,
);

let routeSyncLock = false;
let pendingRouteHandle = false;
let lastDrawerRouteKey = '';

const listFilters = () => ({
	taskName: filterTaskName.value,
	status: filterStatus.value,
	algorithmCode: filterAlgorithm.value,
});

const syncFiltersToRoute = () => {
	if (routeSyncLock) return;
	const stalePath = route.path;
	const staleQuery = locationQueryToRecord(route.query);
	const staleTagsUrl = buildTagsViewUrl(stalePath, staleQuery);
	const next = mergeTaskRouteQuery(route.query, {
		task_name: filterTaskName.value.trim() || undefined,
		status: filterStatus.value || undefined,
		algorithm: filterAlgorithm.value || undefined,
		view: viewMode.value,
	});
	const nextTagsUrl = buildTagsViewUrl(stalePath, next);
	router.replace({ path: stalePath, query: next }).finally(() => {
		// query 变化时 tagsView 会新增标签; 清理旧 url 避免视图/筛选切换产生重复「任务管理」
		if (staleTagsUrl !== nextTagsUrl) {
			nextTick(() => {
				mittBus.emit('onRemoveStaleTagsView', { path: stalePath, url: staleTagsUrl });
			});
		}
	});
};

const syncTableSearch = () => {
	crudExpose.setSearchFormData({
		form: {
			task_name: filterTaskName.value.trim() || undefined,
			status: filterStatus.value || undefined,
			algorithm_code: filterAlgorithm.value || undefined,
		},
	});
};

const applyFilters = () => {
	cardPage.value = 1;
	syncFiltersToRoute();
	if (viewMode.value === 'table') {
		syncTableSearch();
		crudExpose.doSearch({ goFirstPage: true });
	} else {
		loadCardRows();
	}
};

const resetFilters = () => {
	filterTaskName.value = '';
	filterStatus.value = '';
	filterAlgorithm.value = '';
	cardPage.value = 1;
	syncFiltersToRoute();
	syncTableSearch();
	if (viewMode.value === 'table') {
		crudExpose.doSearch({ goFirstPage: true });
	} else {
		loadCardRows();
	}
};

const refreshAll = () => {
	if (viewMode.value === 'table') {
		crudExpose.doRefresh();
	} else {
		loadCardRows();
	}
	checkAndRefresh();
};

const replaceRouteQuery = (patch: Record<string, string | number | undefined | null>) => {
	routeSyncLock = true;
	const next = mergeTaskRouteQuery(route.query, patch);
	router.replace({ path: route.path, query: next }).finally(() => {
		routeSyncLock = false;
	});
};

const clearDrawerRoute = () => {
	const staleQuery = locationQueryToRecord(route.query);
	const stalePath = route.path;
	const staleTagsUrl = buildTagsViewUrl(stalePath, staleQuery);
	lastDrawerRouteKey = '';
	routeSyncLock = true;
	const next = clearDrawerRouteQuery(route.query);
	router.replace({ path: route.path, query: next }).finally(() => {
		routeSyncLock = false;
		if (isEphemeralRouteQuery(staleQuery)) {
			mittBus.emit('onRemoveStaleTagsView', { path: stalePath, url: staleTagsUrl });
		}
	});
};

const fetchTaskRow = async (taskId: number): Promise<NasTask | null> => {
	try {
		const res: any = await GetObj(taskId);
		return res.data || null;
	} catch {
		return null;
	}
};

const openCreate = () => {
	createTaskRef.value.open();
};

const openRetrain = (row: NasTask) => retrainRef.value?.open(row);

const openDetail = (row: NasTask, opts?: { tab?: string; syncRoute?: boolean }) => {
	if (!detailRef.value?.open) {
		console.error('Detail 组件未就绪');
		return;
	}
	detailRef.value.open(row, { tab: opts?.tab });
	if (opts?.syncRoute !== false) {
		replaceRouteQuery({
			taskId: row.id,
			drawer: 'detail',
			tab: opts?.tab && opts.tab !== 'overview' ? opts.tab : undefined,
			action: undefined,
			compare: undefined,
		});
	}
};

const openLog = (row: NasTask, syncRoute = true) => {
	logViewerRef.value?.open(row);
	if (syncRoute) {
		replaceRouteQuery({
			taskId: row.id,
			drawer: 'log',
			tab: undefined,
			action: undefined,
			compare: undefined,
		});
	}
};

const openCompare = (ids?: number[]) => {
	compareRef.value?.open(ids);
	if (ids?.length) {
		replaceRouteQuery({
			compare: ids.join(','),
			action: undefined,
			taskId: undefined,
			drawer: undefined,
			tab: undefined,
		});
	}
};

const openExperiment = () => {
	experimentRef.value?.open();
};

const onDetailClosed = () => clearDrawerRoute();
const onLogClosed = () => clearDrawerRoute();
const onCompareClosed = () => clearDrawerRoute();
const onActionDialogClosed = () => clearDrawerRoute();

const onDetailRefresh = (taskId?: number) => {
	if (taskId) {
		refreshTaskRowsByIds(crudExpose, [taskId]);
	}
	checkAndRefresh();
};

const onRetrainSuccess = (taskId?: number) => {
	if (taskId) {
		refreshTaskRowsByIds(crudExpose, [taskId]);
	} else {
		crudExpose.doRefresh();
	}
	checkAndRefresh();
};

const onCreateSuccess = () => {
	clearDrawerRoute();
	refreshAll();
};

const handleCardSubmit = async (row: NasTask) => {
	try {
		await submitTask(row);
		refreshAll();
	} catch {
		// 用户取消或请求失败
	}
};

const handleCardCancel = async (row: NasTask) => {
	try {
		await cancelTask(row);
		refreshAll();
	} catch {
		// 用户取消或请求失败
	}
};

const handleCardDelete = async (row: NasTask) => {
	try {
		await deleteTask(row);
		refreshAll();
	} catch {
		// 用户取消或请求失败
	}
};

const handleRecover = async () => {
	try {
		await recoverZombieTasks();
		refreshAll();
	} catch {
		// 用户取消或请求失败
	}
};

const autoRefreshing = ref(false);
const statusHint = ref('');
const statusLevel = ref<'success' | 'warning' | 'info'>('info');
const healthInfo = ref<any>(null);
const workerStatus = ref<any>(null);

const { crudBinding, crudRef, crudExpose } = useFs({
	createCrudOptions,
	context: {
		openCreate,
		openRetrain,
		openDetail: (row: NasTask) => openDetail(row),
		openLog: (row: NasTask) => openLog(row),
		openCompare,
		openExperiment,
		autoRefreshing,
	},
});

const loadCardRows = async (options?: { silent?: boolean }) => {
	if (!options?.silent) cardLoaded.value = false;
	try {
		const res: any = await GetList({
			page: cardPage.value,
			limit: cardPageSize.value,
			...buildListQueryParams(listFilters()),
		});
		cardRows.value = res.data || [];
		cardTotal.value = res.total ?? cardRows.value.length;
	} finally {
		cardLoaded.value = true;
	}
};

const onCardPageSizeChange = () => {
	cardPage.value = 1;
	loadCardRows();
};

const loadAlgorithmOptions = async () => {
	try {
		const res: any = await GetAlgorithms();
		algorithmOptions.value = (res.data || []).filter((item: any) => item.status !== false);
	} catch {
		algorithmOptions.value = [];
	}
};

watch(viewMode, (mode) => {
	localStorage.setItem(VIEW_MODE_KEY, mode);
	syncFiltersToRoute();
	if (mode === 'card') loadCardRows();
});

const buildStatusHint = (ws: any) => {
	const running = ws.running || 0;
	const pending = ws.pending || 0;
	if (ws.level === 'warning' && running > 0) {
		statusLevel.value = 'success';
		statusHint.value = `Worker 在线, ${running} 个任务训练中`;
		return;
	}
	if (ws.hint) {
		statusLevel.value = ws.level || 'info';
		statusHint.value = ws.hint;
		return;
	}
	if (running > 0) {
		statusLevel.value = 'success';
		statusHint.value = `Worker 在线, ${running} 个任务训练中`;
		return;
	}
	if (autoRefreshing.value || pending > 0) {
		statusLevel.value = 'success';
		statusHint.value = `Worker 在线, 排队 ${pending} 个, 进度自动更新`;
		return;
	}
	statusLevel.value = 'success';
	statusHint.value = 'Worker 在线, 当前没有排队任务';
};

let refreshTimer: ReturnType<typeof setInterval> | null = null;
let wasActive = false;
const streamActive = ref(false);

const patchCardRows = (patches: Partial<NasTask>[]) => {
	if (!patches.length || !cardRows.value.length) return;
	const byId = new Map(patches.map((patch) => [patch.id, patch]));
	cardRows.value = cardRows.value.map((row) => {
		const patch = byId.get(row.id);
		if (!patch) return row;
		const next = { ...row } as Record<string, unknown>;
		mergeTaskRowPatch(next, patch as Record<string, unknown>);
		return next as NasTask;
	});
};

const applyStreamPayload = async (payload: {
	active_count: number;
	active_ids: number[];
	tasks: Partial<NasTask>[];
	stats?: { running: number; pending: number };
}) => {
	const hasActive = payload.active_count > 0;
	autoRefreshing.value = hasActive;
	const tableData = crudExpose.getTableData?.() || [];
	if (payload.tasks?.length) {
		const byId = new Map(payload.tasks.map((patch) => [patch.id, patch]));
		for (const row of tableData) {
			const patch = byId.get(row.id);
			if (patch) mergeTaskRowPatch(row as Record<string, unknown>, patch as Record<string, unknown>);
		}
		patchCardRows(payload.tasks);
		const missingIds = resolveRowRefreshIds(tableData, payload.active_ids, true).filter((id) => !byId.has(id));
		if (missingIds.length) {
			await refreshTaskRowsByIds(crudExpose, missingIds);
			if (viewMode.value === 'card') await loadCardRows({ silent: true });
		}
	}
	if (viewMode.value === 'card' && (hasActive || wasActive) && !payload.tasks?.length) {
		await loadCardRows({ silent: true });
	}
	wasActive = hasActive;
};

const refreshWorkerHealth = async () => {
	const [workerRes, healthRes]: any = await Promise.all([GetWorkerStatus(), GetPlatformHealth()]);
	healthInfo.value = healthRes.data || null;
	workerStatus.value = workerRes.data || {};
	buildStatusHint(workerRes.data || {});
};

const { start: startTaskStream, stop: stopTaskStream, connected: streamConnected } = useNasTaskStream({
	scope: 'list',
	onUpdate: (payload) => {
		streamActive.value = true;
		void applyStreamPayload(payload);
	},
	onError: () => {
		streamActive.value = false;
	},
	onClose: () => {
		streamActive.value = false;
	},
});

watch(streamConnected, (value) => {
	streamActive.value = value;
});

const checkAndRefresh = async () => {
	try {
		if (streamActive.value) {
			await refreshWorkerHealth();
			return;
		}
		const [activeRes, workerRes, healthRes]: any = await Promise.all([
			GetActiveCount(),
			GetWorkerStatus(),
			GetPlatformHealth(),
		]);
		healthInfo.value = healthRes.data || null;
		workerStatus.value = workerRes.data || {};
		const activeIds: number[] = activeRes.data?.ids || [];
		const hasActive = (activeRes.data?.count ?? activeIds.length) > 0;
		autoRefreshing.value = hasActive;
		buildStatusHint(workerRes.data || {});

		const tableData = crudExpose.getTableData?.() || [];
		if ((hasActive || wasActive) && tableData.length) {
			const ids = resolveRowRefreshIds(tableData, activeIds, true);
			if (ids.length) {
				await refreshTaskRowsByIds(crudExpose, ids);
			}
		}
		if (viewMode.value === 'card' && (hasActive || wasActive)) {
			await loadCardRows({ silent: true });
		}
		wasActive = hasActive;
	} catch {
		// 单次查询失败忽略
	}
};

const applyRouteFilters = (parsed: ReturnType<typeof parseTaskRouteQuery>) => {
	filterTaskName.value = parsed.filters.taskName;
	filterStatus.value = parsed.filters.status;
	filterAlgorithm.value = parsed.filters.algorithmCode;
	if (parsed.viewMode) {
		viewMode.value = parsed.viewMode;
		localStorage.setItem(VIEW_MODE_KEY, parsed.viewMode);
	}
};

const refreshListByFilters = () => {
	syncTableSearch();
	if (viewMode.value === 'table') {
		crudExpose.doSearch({ goFirstPage: true });
	} else {
		cardPage.value = 1;
		loadCardRows();
	}
};

const handleRouteFilters = () => {
	if (routeSyncLock) return;
	const parsed = parseTaskRouteQuery(route.query);
	applyRouteFilters(parsed);
	refreshListByFilters();
};

const handleRouteDrawer = async () => {
	if (routeSyncLock) return;
	const parsed = parseTaskRouteQuery(route.query);
	const drawerKey = [
		parsed.action,
		parsed.taskId,
		parsed.drawer,
		parsed.tab,
		parsed.compareIds.join(','),
		parsed.createPreset.algorithmCode || '',
		parsed.createPreset.datasetCode || '',
	].join('|');
	if (drawerKey === lastDrawerRouteKey) return;
	lastDrawerRouteKey = drawerKey;

	if (parsed.taskId && parsed.drawer === 'detail') {
		const row = (await fetchTaskRow(parsed.taskId)) || cardRows.value.find((item) => item.id === parsed.taskId);
		if (row) openDetail(row, { tab: parsed.tab, syncRoute: false });
		else pendingRouteHandle = true;
		return;
	}
	if (parsed.taskId && parsed.drawer === 'log') {
		const row = (await fetchTaskRow(parsed.taskId)) || cardRows.value.find((item) => item.id === parsed.taskId);
		if (row) openLog(row, false);
		else pendingRouteHandle = true;
		return;
	}
	if (parsed.compareIds.length >= 2) {
		compareRef.value.open(parsed.compareIds);
		return;
	}
	if (parsed.action === 'create') {
		const preset = parsed.createPreset.algorithmCode || parsed.createPreset.datasetCode ? parsed.createPreset : undefined;
		createTaskRef.value.open(preset);
		return;
	}
	if (parsed.action === 'compare') {
		compareRef.value.open();
		return;
	}
	if (parsed.action === 'experiment') {
		experimentRef.value?.open();
	}
};

watch(
	() =>
		[
			route.query.task_name,
			route.query.status,
			route.query.algorithm,
			route.query.view,
		].map((item) => queryStr(item as any)).join('|'),
	handleRouteFilters,
);

watch(
	() =>
		[
			route.query.action,
			route.query.taskId,
			route.query.drawer,
			route.query.tab,
			route.query.compare,
			route.query.prefill_algorithm,
			route.query.prefill_dataset,
		].map((item) => queryStr(item as any)).join('|'),
	handleRouteDrawer,
);

onMounted(async () => {
	await loadAlgorithmOptions();
	const parsed = parseTaskRouteQuery(route.query);
	applyRouteFilters(parsed);
	syncTableSearch();
	crudExpose.doRefresh();
	if (viewMode.value === 'card') {
		await loadCardRows();
	} else {
		cardLoaded.value = true;
	}
	startTaskStream();
	checkAndRefresh();
	refreshTimer = setInterval(checkAndRefresh, 4000);
	await handleRouteDrawer();
});

watch(cardLoaded, async (loaded) => {
	if (!loaded || !pendingRouteHandle) return;
	pendingRouteHandle = false;
	const parsed = parseTaskRouteQuery(route.query);
	if (parsed.taskId && parsed.drawer === 'detail') {
		const row = cardRows.value.find((item) => item.id === parsed.taskId) || (await fetchTaskRow(parsed.taskId));
		if (row) openDetail(row, { tab: parsed.tab, syncRoute: false });
	} else if (parsed.taskId && parsed.drawer === 'log') {
		const row = cardRows.value.find((item) => item.id === parsed.taskId) || (await fetchTaskRow(parsed.taskId));
		if (row) openLog(row, false);
	}
});

onBeforeUnmount(() => {
	stopTaskStream();
	if (refreshTimer) {
		clearInterval(refreshTimer);
		refreshTimer = null;
	}
});
</script>

<style scoped lang="scss">
@import '../shared/nasTheme.scss';
</style>
