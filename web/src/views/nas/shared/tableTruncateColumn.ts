import { h, type VNode } from 'vue';
import TruncateTooltip from './TruncateTooltip.vue';

/** fast-crud 表格列: 固定宽度 + 截断 + 悬浮展示全文 */
export function truncateCellColumn(options: {
	width?: number;
	lines?: number;
	getText: (row: any) => string;
}) {
	const { width = 160, lines = 2, getText } = options;
	return {
		width,
		minWidth: width,
		showOverflowTooltip: false,
		cellRender: ({ row }: any): VNode =>
			h(TruncateTooltip, {
				text: getText(row) || '-',
				lines,
				class: 'nas-table-cell-truncate',
			}),
	};
}
