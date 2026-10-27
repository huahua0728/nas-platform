/** NAS 任务模块共享类型(与后端 serializers 对齐) */

import type { AlgorithmCapabilities } from './capabilities';
import type { PresetCatalog, SearchPreset } from './presets';

export type NasAlgorithmRef = {
	id?: number;
	code?: string;
	name?: string;
	capabilities?: AlgorithmCapabilities;
	capabilities_normalized?: AlgorithmCapabilities;
	preset_catalog?: PresetCatalog;
	params_schema?: Record<string, SchemaField>;
	retrain_params_schema?: Record<string, SchemaField>;
	default_params?: Record<string, unknown>;
};

export type SchemaField = {
	label?: string;
	type?: 'number' | 'boolean' | 'select' | 'text' | string;
	default?: unknown;
	min?: number;
	max?: number;
	step?: number;
	options?: string[];
	helper?: string;
};

export type NasTask = {
	id: number;
	task_name: string;
	status: 'pending' | 'running' | 'success' | 'failed' | 'cancelled' | string;
	status_label?: string;
	current_phase?: 'search' | 'retrain' | string;
	algorithm?: number;
	algorithm_name?: string;
	algorithm_code?: string;
	algorithm_params_schema?: Record<string, SchemaField>;
	algorithm_capabilities?: AlgorithmCapabilities;
	dataset?: number;
	dataset_name?: string;
	params?: Record<string, unknown>;
	retrain_params?: Record<string, unknown>;
	current_epoch?: number;
	total_epochs?: number;
	phase_total_epochs?: number;
	progress?: number;
	error_msg?: string;
	error_msg_display?: string;
	error_log_tail?: string | null;
	experiment_group_name?: string | null;
	seed?: number | null;
	has_genotype?: boolean;
	has_search_result?: boolean;
	supports_retrain?: boolean;
	search_acc?: number | null;
	eval_acc?: number | null;
	celery_task_id?: string | null;
	create_datetime?: string;
	started_time?: string | null;
	finished_time?: string | null;
};

export type NasResult = {
	id?: number;
	task?: number;
	genotype?: GenotypeDict;
	genotype_text?: string;
	best_acc?: number;
	best_epoch?: number;
	eval_best_acc?: number | null;
	eval_best_epoch?: number | null;
	params_m?: number | null;
	flops_m?: number | null;
	arch_image?: string | null;
	model_path?: string | null;
	artifacts?: {
		model?: string;
		onnx?: string;
		[key: string]: string | undefined;
	};
	result_payload?: {
		sample_history?: SampleHistoryItem[];
		[key: string]: unknown;
	};
	result_summary?: string;
};

export type GenotypeDict = {
	normal: { op: string; from: number }[];
	normal_concat?: number[];
	reduce: { op: string; from: number }[];
	reduce_concat?: number[];
};

export type SampleHistoryItem = {
	sample?: number;
	step?: number;
	val_acc?: number;
	is_best?: boolean;
	genotype?: GenotypeDict;
};

export type NasMetric = {
	id?: number;
	task?: number;
	phase?: 'search' | 'retrain' | string;
	epoch?: number;
	train_loss?: number | null;
	train_acc?: number | null;
	val_loss?: number | null;
	val_acc?: number | null;
	extra?: Record<string, unknown> & {
		phase?: string;
		sample_idx?: number;
		is_best?: boolean;
		genotype?: GenotypeDict;
		alphas?: Record<string, unknown>;
		val_probe?: boolean;
	};
};

export type BaselineCompareRow = {
	task_id?: number;
	task_name?: string;
	algorithm_code?: string;
	algorithm_name?: string;
	search_preset?: SearchPreset | string | null;
	search_best_acc?: number | null;
	eval_best_acc?: number | null;
	params_m?: number | null;
	duration_s?: number | null;
};

export type BaselineCompareResponse = {
	supported: boolean;
	message?: string;
	dataset_name?: string;
	current_algorithm_name?: string;
	peer_algorithm_name?: string;
	peer_algorithm_code?: string;
	current?: BaselineCompareRow | null;
	peer?: BaselineCompareRow | null;
	preset_matched?: boolean;
	fairness_note?: string | null;
	note?: string;
};

export type CreateTaskPreset = {
	algorithmId?: number;
	algorithmCode?: string;
	datasetId?: number;
	datasetCode?: string;
	initialStep?: number;
};
