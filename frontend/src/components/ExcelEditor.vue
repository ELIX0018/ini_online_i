<template>
  <div class="excel-editor">
    <div class="excel-toolbar" v-if="showToolbar">
      <div class="toolbar-group">
        <button class="toolbar-btn" @click="insertRowAbove" title="在上方插入行">
          ⬆️ 插入行
        </button>
        <button class="toolbar-btn" @click="insertRowBelow" title="在下方插入行">
          ⬇️ 插入行
        </button>
        <button class="toolbar-btn" @click="insertColumnLeft" title="在左侧插入列">
          ⬅️ 插入列
        </button>
        <button class="toolbar-btn" @click="insertColumnRight" title="在右侧插入列">
          ➡️ 插入列
        </button>
        <button class="toolbar-btn danger" @click="deleteRow" :disabled="!hasRowSelection" title="删除选中行">
          🗑️ 删除行
        </button>
        <button class="toolbar-btn danger" @click="deleteColumn" :disabled="!hasColumnSelection" title="删除选中列">
          🗑️ 删除列
        </button>
      </div>

      <div class="toolbar-divider"></div>

      <div class="toolbar-group">
        <button class="toolbar-btn" @click="mergeCells" :disabled="!canMerge" title="合并单元格">
          🔗 合并
        </button>
        <button class="toolbar-btn" @click="splitCell" :disabled="!canSplit" title="拆分单元格">
          ✂️ 拆分
        </button>
      </div>

      <div class="toolbar-divider"></div>

      <div class="toolbar-group">
        <label class="toolbar-label">填充颜色:</label>
        <input type="color" v-model="currentFillColor" @change="applyFillColor" class="color-picker" />
        <button class="toolbar-btn" @click="clearFillColor" title="清除填充颜色">
          🎨 清除
        </button>
      </div>

      <div class="toolbar-divider"></div>

      <div class="toolbar-group">
        <label class="toolbar-label">边框:</label>
        <select v-model="currentBorderStyle" class="toolbar-select">
          <option value="">无</option>
          <option value="thin">细</option>
          <option value="medium">中</option>
          <option value="thick">粗</option>
          <option value="dashed">虚线</option>
          <option value="dotted">点线</option>
        </select>
        <input type="color" v-model="currentBorderColor" class="color-picker" />
        <div class="border-buttons">
          <button class="toolbar-btn" @click="applyBorder('all')" title="全部边框">
            田
          </button>
          <button class="toolbar-btn" @click="applyBorder('top')" title="上边框">
            ▁
          </button>
          <button class="toolbar-btn" @click="applyBorder('bottom')" title="下边框">
            ▔
          </button>
          <button class="toolbar-btn" @click="applyBorder('left')" title="左边框">
            ▏
          </button>
          <button class="toolbar-btn" @click="applyBorder('right')" title="右边框">
            ▕
          </button>
          <button class="toolbar-btn" @click="clearBorders" title="清除边框">
            ❌
          </button>
        </div>
      </div>

      <div class="toolbar-divider"></div>

      <div class="toolbar-group">
        <label class="toolbar-label">工作表:</label>
        <select v-model="activeSheetIndex" @change="switchSheet" class="toolbar-select">
          <option v-for="(sheet, idx) in sheets" :key="idx" :value="idx">
            {{ sheet.name }}
          </option>
        </select>
      </div>
    </div>

    <div class="excel-container" ref="editorContainer">
      <table class="excel-table" ref="excelTable">
        <thead>
          <tr>
            <th class="row-header-cell corner-cell"></th>
            <th 
              v-for="(col, colIdx) in currentSheetData[0] || []" 
              :key="colIdx"
              class="col-header-cell"
              :class="{ selected: isColumnSelected(colIdx) }"
              @click="selectColumn(colIdx)"
            >
              {{ getColumnLetter(colIdx) }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, rowIdx) in currentSheetData" :key="rowIdx">
            <td 
              class="row-header-cell"
              :class="{ selected: isRowSelected(rowIdx) }"
              @click="selectRow(rowIdx)"
            >
              {{ rowIdx + 1 }}
            </td>
            <td 
              v-for="(cell, colIdx) in row" 
              :key="colIdx"
              class="cell"
              :class="getCellClass(rowIdx, colIdx)"
              :style="getCellStyle(rowIdx, colIdx)"
              :colspan="getColSpan(rowIdx, colIdx)"
              :rowspan="getRowSpan(rowIdx, colIdx)"
              :data-row="rowIdx"
              :data-col="colIdx"
              @click="selectCell(rowIdx, colIdx, $event)"
              @mousedown="startSelection(rowIdx, colIdx)"
              @mouseover="updateSelection(rowIdx, colIdx)"
              @mouseup="endSelection"
              @dblclick="startEditing(rowIdx, colIdx)"
              v-show="!isHiddenCell(rowIdx, colIdx)"
            >
              <template v-if="editingCell && editingCell.row === rowIdx && editingCell.col === colIdx">
                <input 
                  ref="cellInput"
                  v-model="editingValue"
                  class="cell-input"
                  @blur="stopEditing"
                  @keyup.enter="stopEditing"
                  @keyup.esc="cancelEditing"
                  @click.stop
                />
              </template>
              <template v-else>
                {{ getCellDisplayValue(rowIdx, colIdx) }}
              </template>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="excel-statusbar" v-if="showStatusbar">
      <span v-if="selectedRange">
        选中: {{ selectedRange.startRow + 1 }}{{ getColumnLetter(selectedRange.startCol) }} - 
        {{ selectedRange.endRow + 1 }}{{ getColumnLetter(selectedRange.endCol) }}
      </span>
      <span v-else-if="selectedCell">
        单元格: {{ selectedCell.row + 1 }}{{ getColumnLetter(selectedCell.col) }}
      </span>
      <span class="statusbar-spacer"></span>
      <span>工作表: {{ currentSheet?.name || 'Sheet1' }}</span>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'

const props = defineProps({
  content: {
    type: Object,
    default: () => ({ sheets: [{ name: 'Sheet1', data: [['']], merges: [], cellStyles: {} }] })
  },
  remoteUsers: {
    type: Array,
    default: () => []
  },
  currentUser: {
    type: Object,
    default: null
  },
  showToolbar: {
    type: Boolean,
    default: true
  },
  showStatusbar: {
    type: Boolean,
    default: true
  }
})

const emit = defineEmits(['cursor-change', 'content-change'])

const editorContainer = ref(null)
const excelTable = ref(null)
const cellInput = ref(null)

const sheets = ref([])
const activeSheetIndex = ref(0)
const selectedCell = ref(null)
const selectedRange = ref(null)
const selectedRows = ref(new Set())
const selectedColumns = ref(new Set())
const editingCell = ref(null)
const editingValue = ref('')
const isSelecting = ref(false)
const selectionStart = ref(null)

const currentFillColor = ref('#FFFF00')
const currentBorderStyle = ref('thin')
const currentBorderColor = ref('#000000')

const defaultSheet = () => ({
  name: 'Sheet1',
  index: 0,
  data: [['', ''], ['', '']],
  merges: [],
  cellStyles: {},
  rowCount: 2,
  colCount: 2
})

watch(() => props.content, (newContent) => {
  if (newContent && newContent.sheets) {
    sheets.value = newContent.sheets
    activeSheetIndex.value = newContent.activeSheet || 0
  }
}, { immediate: true, deep: true })

const currentSheet = computed(() => {
  return sheets.value[activeSheetIndex.value] || defaultSheet()
})

const currentSheetData = computed(() => {
  return currentSheet.value.data || [['']]
})

const currentSheetMerges = computed(() => {
  return currentSheet.value.merges || []
})

const currentSheetStyles = computed(() => {
  return currentSheet.value.cellStyles || {}
})

const hasRowSelection = computed(() => selectedRows.value.size > 0)
const hasColumnSelection = computed(() => selectedColumns.value.size > 0)

const canMerge = computed(() => {
  if (!selectedRange.value) return false
  const { startRow, startCol, endRow, endCol } = selectedRange.value
  return startRow !== endRow || startCol !== endCol
})

const canSplit = computed(() => {
  if (!selectedCell.value) return false
  const { row, col } = selectedCell.value
  return currentSheetMerges.value.some(m => 
    m.startRow === row && m.startCol === col && 
    (m.endRow > m.startRow || m.endCol > m.startCol)
  )
})

function getColumnLetter(index) {
  let result = ''
  let i = index
  while (i >= 0) {
    result = String.fromCharCode((i % 26) + 65) + result
    i = Math.floor(i / 26) - 1
  }
  return result
}

function getCellClass(rowIdx, colIdx) {
  const classes = []
  
  if (selectedCell.value && selectedCell.value.row === rowIdx && selectedCell.value.col === colIdx) {
    classes.push('selected')
  }
  
  if (isInSelectionRange(rowIdx, colIdx)) {
    classes.push('in-range')
  }
  
  if (isHiddenCell(rowIdx, colIdx)) {
    classes.push('hidden-cell')
  }
  
  return classes
}

function getCellStyle(rowIdx, colIdx) {
  const styleKey = `${rowIdx},${colIdx}`
  const style = currentSheetStyles.value[styleKey] || {}
  const result = {}
  
  if (style.bgColor) {
    result.backgroundColor = style.bgColor
  }
  
  if (style.border) {
    const border = style.border
    if (border.top) {
      result.borderTop = getBorderStyle(border.top)
    }
    if (border.bottom) {
      result.borderBottom = getBorderStyle(border.bottom)
    }
    if (border.left) {
      result.borderLeft = getBorderStyle(border.left)
    }
    if (border.right) {
      result.borderRight = getBorderStyle(border.right)
    }
  }
  
  return result
}

function getBorderStyle(borderConfig) {
  const styleMap = {
    thin: '1px',
    medium: '2px',
    thick: '3px',
    dashed: '1px dashed',
    dotted: '1px dotted'
  }
  const width = styleMap[borderConfig.style] || '1px'
  const color = borderConfig.color || '#000000'
  return `${width} solid ${color}`
}

function getColSpan(rowIdx, colIdx) {
  const merge = findMerge(rowIdx, colIdx)
  if (merge && merge.startRow === rowIdx && merge.startCol === colIdx) {
    return merge.endCol - merge.startCol + 1
  }
  return 1
}

function getRowSpan(rowIdx, colIdx) {
  const merge = findMerge(rowIdx, colIdx)
  if (merge && merge.startRow === rowIdx && merge.startCol === colIdx) {
    return merge.endRow - merge.startRow + 1
  }
  return 1
}

function isHiddenCell(rowIdx, colIdx) {
  const merge = findMerge(rowIdx, colIdx)
  if (merge && (merge.startRow !== rowIdx || merge.startCol !== colIdx)) {
    return true
  }
  return false
}

function findMerge(rowIdx, colIdx) {
  return currentSheetMerges.value.find(m => 
    rowIdx >= m.startRow && rowIdx <= m.endRow &&
    colIdx >= m.startCol && colIdx <= m.endCol
  )
}

function getCellDisplayValue(rowIdx, colIdx) {
  const merge = findMerge(rowIdx, colIdx)
  if (merge) {
    return currentSheetData.value[merge.startRow]?.[merge.startCol] ?? ''
  }
  return currentSheetData.value[rowIdx]?.[colIdx] ?? ''
}

function selectCell(rowIdx, colIdx, event) {
  if (editingCell.value) {
    stopEditing()
  }
  
  if (event.shiftKey && selectedCell.value) {
    selectedRange.value = {
      startRow: Math.min(selectedCell.value.row, rowIdx),
      startCol: Math.min(selectedCell.value.col, colIdx),
      endRow: Math.max(selectedCell.value.row, rowIdx),
      endCol: Math.max(selectedCell.value.col, colIdx)
    }
  } else {
    selectedCell.value = { row: rowIdx, col: colIdx }
    selectedRange.value = null
  }
  
  selectedRows.value.clear()
  selectedColumns.value.clear()
  
  emit('cursor-change', rowIdx)
}

function startSelection(rowIdx, colIdx) {
  isSelecting.value = true
  selectionStart.value = { row: rowIdx, col: colIdx }
  selectedCell.value = { row: rowIdx, col: colIdx }
  selectedRange.value = null
}

function updateSelection(rowIdx, colIdx) {
  if (!isSelecting.value || !selectionStart.value) return
  
  selectedRange.value = {
    startRow: Math.min(selectionStart.value.row, rowIdx),
    startCol: Math.min(selectionStart.value.col, colIdx),
    endRow: Math.max(selectionStart.value.row, rowIdx),
    endCol: Math.max(selectionStart.value.col, colIdx)
  }
}

function endSelection() {
  isSelecting.value = false
  selectionStart.value = null
}

function isInSelectionRange(rowIdx, colIdx) {
  if (!selectedRange.value) return false
  const { startRow, startCol, endRow, endCol } = selectedRange.value
  return rowIdx >= startRow && rowIdx <= endRow && colIdx >= startCol && colIdx <= endCol
}

function selectRow(rowIdx) {
  selectedCell.value = null
  selectedRange.value = null
  if (selectedRows.value.has(rowIdx)) {
    selectedRows.value.delete(rowIdx)
  } else {
    selectedRows.value.add(rowIdx)
  }
  selectedColumns.value.clear()
}

function selectColumn(colIdx) {
  selectedCell.value = null
  selectedRange.value = null
  if (selectedColumns.value.has(colIdx)) {
    selectedColumns.value.delete(colIdx)
  } else {
    selectedColumns.value.add(colIdx)
  }
  selectedRows.value.clear()
}

function isRowSelected(rowIdx) {
  return selectedRows.value.has(rowIdx)
}

function isColumnSelected(colIdx) {
  return selectedColumns.value.has(colIdx)
}

function startEditing(rowIdx, colIdx) {
  const merge = findMerge(rowIdx, colIdx)
  if (merge) {
    editingCell.value = { row: merge.startRow, col: merge.startCol }
    editingValue.value = currentSheetData.value[merge.startRow]?.[merge.startCol] ?? ''
  } else {
    editingCell.value = { row: rowIdx, col: colIdx }
    editingValue.value = currentSheetData.value[rowIdx]?.[colIdx] ?? ''
  }
  
  nextTick(() => {
    if (cellInput.value) {
      cellInput.value.focus()
      cellInput.value.select()
    }
  })
}

function stopEditing() {
  if (!editingCell.value) return
  
  const { row, col } = editingCell.value
  const oldValue = currentSheetData.value[row]?.[col]
  
  if (oldValue !== editingValue.value) {
    currentSheetData.value[row][col] = editingValue.value
    emitChange()
  }
  
  editingCell.value = null
  editingValue.value = ''
}

function cancelEditing() {
  editingCell.value = null
  editingValue.value = ''
}

function emitChange() {
  const newContent = {
    sheets: sheets.value,
    activeSheet: activeSheetIndex.value
  }
  emit('content-change', newContent, selectedCell.value?.row || 0)
}

function insertRowAbove() {
  const targetRow = selectedCell.value?.row ?? selectedRange.value?.startRow ?? 0
  const newRow = Array(currentSheetData.value[0]?.length || 1).fill('')
  currentSheetData.value.splice(targetRow, 0, newRow)
  
  adjustMergesForRowInsert(targetRow)
  
  currentSheet.value.rowCount = currentSheetData.value.length
  emitChange()
}

function insertRowBelow() {
  const targetRow = selectedCell.value?.row ?? selectedRange.value?.endRow ?? currentSheetData.value.length - 1
  const newRow = Array(currentSheetData.value[0]?.length || 1).fill('')
  currentSheetData.value.splice(targetRow + 1, 0, newRow)
  
  adjustMergesForRowInsert(targetRow + 1)
  
  currentSheet.value.rowCount = currentSheetData.value.length
  emitChange()
}

function insertColumnLeft() {
  const targetCol = selectedCell.value?.col ?? selectedRange.value?.startCol ?? 0
  for (let i = 0; i < currentSheetData.value.length; i++) {
    currentSheetData.value[i].splice(targetCol, 0, '')
  }
  
  adjustMergesForColInsert(targetCol)
  
  currentSheet.value.colCount = currentSheetData.value[0]?.length || 0
  emitChange()
}

function insertColumnRight() {
  const targetCol = selectedCell.value?.col ?? selectedRange.value?.endCol ?? currentSheetData.value[0]?.length - 1 ?? 0
  for (let i = 0; i < currentSheetData.value.length; i++) {
    currentSheetData.value[i].splice(targetCol + 1, 0, '')
  }
  
  adjustMergesForColInsert(targetCol + 1)
  
  currentSheet.value.colCount = currentSheetData.value[0]?.length || 0
  emitChange()
}

function deleteRow() {
  if (selectedRows.value.size === 0 && !selectedCell.value && !selectedRange.value) return
  
  const rowsToDelete = new Set()
  if (selectedRows.value.size > 0) {
    rowsToDelete.forEach(r => rowsToDelete.add(r))
  } else if (selectedRange.value) {
    for (let r = selectedRange.value.startRow; r <= selectedRange.value.endRow; r++) {
      rowsToDelete.add(r)
    }
  } else if (selectedCell.value) {
    rowsToDelete.add(selectedCell.value.row)
  }
  
  const sortedRows = Array.from(rowsToDelete).sort((a, b) => b - a)
  
  for (const row of sortedRows) {
    if (row >= 0 && row < currentSheetData.value.length) {
      currentSheetData.value.splice(row, 1)
      adjustMergesForRowDelete(row)
    }
  }
  
  if (currentSheetData.value.length === 0) {
    currentSheetData.value.push([''])
  }
  
  currentSheet.value.rowCount = currentSheetData.value.length
  selectedRows.value.clear()
  selectedCell.value = null
  selectedRange.value = null
  emitChange()
}

function deleteColumn() {
  if (selectedColumns.value.size === 0 && !selectedCell.value && !selectedRange.value) return
  
  const colsToDelete = new Set()
  if (selectedColumns.value.size > 0) {
    colsToDelete.forEach(c => colsToDelete.add(c))
  } else if (selectedRange.value) {
    for (let c = selectedRange.value.startCol; c <= selectedRange.value.endCol; c++) {
      colsToDelete.add(c)
    }
  } else if (selectedCell.value) {
    colsToDelete.add(selectedCell.value.col)
  }
  
  const sortedCols = Array.from(colsToDelete).sort((a, b) => b - a)
  
  for (const col of sortedCols) {
    if (col >= 0 && col < (currentSheetData.value[0]?.length || 0)) {
      for (let i = 0; i < currentSheetData.value.length; i++) {
        currentSheetData.value[i].splice(col, 1)
      }
      adjustMergesForColDelete(col)
    }
  }
  
  if (currentSheetData.value[0]?.length === 0) {
    for (let i = 0; i < currentSheetData.value.length; i++) {
      currentSheetData.value[i].push('')
    }
  }
  
  currentSheet.value.colCount = currentSheetData.value[0]?.length || 0
  selectedColumns.value.clear()
  selectedCell.value = null
  selectedRange.value = null
  emitChange()
}

function adjustMergesForRowInsert(insertRow) {
  for (const merge of currentSheetMerges.value) {
    if (merge.startRow >= insertRow) {
      merge.startRow++
      merge.endRow++
    } else if (merge.endRow >= insertRow) {
      merge.endRow++
    }
  }
}

function adjustMergesForColInsert(insertCol) {
  for (const merge of currentSheetMerges.value) {
    if (merge.startCol >= insertCol) {
      merge.startCol++
      merge.endCol++
    } else if (merge.endCol >= insertCol) {
      merge.endCol++
    }
  }
}

function adjustMergesForRowDelete(deleteRow) {
  const mergesToRemove = []
  for (let i = 0; i < currentSheetMerges.value.length; i++) {
    const merge = currentSheetMerges.value[i]
    if (merge.startRow === deleteRow || merge.endRow === deleteRow) {
      mergesToRemove.push(i)
    } else if (merge.startRow > deleteRow) {
      merge.startRow--
      merge.endRow--
    }
  }
  for (let i = mergesToRemove.length - 1; i >= 0; i--) {
    currentSheetMerges.value.splice(mergesToRemove[i], 1)
  }
}

function adjustMergesForColDelete(deleteCol) {
  const mergesToRemove = []
  for (let i = 0; i < currentSheetMerges.value.length; i++) {
    const merge = currentSheetMerges.value[i]
    if (merge.startCol === deleteCol || merge.endCol === deleteCol) {
      mergesToRemove.push(i)
    } else if (merge.startCol > deleteCol) {
      merge.startCol--
      merge.endCol--
    }
  }
  for (let i = mergesToRemove.length - 1; i >= 0; i--) {
    currentSheetMerges.value.splice(mergesToRemove[i], 1)
  }
}

function mergeCells() {
  if (!selectedRange.value) return
  
  const { startRow, startCol, endRow, endCol } = selectedRange.value
  
  for (let i = currentSheetMerges.value.length - 1; i >= 0; i--) {
    const m = currentSheetMerges.value[i]
    if (m.startRow >= startRow && m.endRow <= endRow && 
        m.startCol >= startCol && m.endCol <= endCol) {
      currentSheetMerges.value.splice(i, 1)
    }
  }
  
  currentSheetMerges.value.push({
    startRow,
    startCol,
    endRow,
    endCol
  })
  
  let mergedValue = ''
  for (let r = startRow; r <= endRow; r++) {
    for (let c = startCol; c <= endCol; c++) {
      const val = currentSheetData.value[r]?.[c]
      if (val && val !== '') {
        mergedValue = val
        break
      }
    }
    if (mergedValue) break
  }
  
  if (currentSheetData.value[startRow]) {
    currentSheetData.value[startRow][startCol] = mergedValue
  }
  
  selectedCell.value = { row: startRow, col: startCol }
  selectedRange.value = null
  
  emitChange()
}

function splitCell() {
  if (!selectedCell.value) return
  
  const { row, col } = selectedCell.value
  const mergeIndex = currentSheetMerges.value.findIndex(m => 
    m.startRow === row && m.startCol === col
  )
  
  if (mergeIndex >= 0) {
    currentSheetMerges.value.splice(mergeIndex, 1)
    emitChange()
  }
}

function applyFillColor() {
  if (selectedCell.value) {
    const { row, col } = selectedCell.value
    const styleKey = `${row},${col}`
    if (!currentSheetStyles.value[styleKey]) {
      currentSheetStyles.value[styleKey] = {}
    }
    currentSheetStyles.value[styleKey].bgColor = currentFillColor.value
    emitChange()
  }
  
  if (selectedRange.value) {
    const { startRow, startCol, endRow, endCol } = selectedRange.value
    for (let r = startRow; r <= endRow; r++) {
      for (let c = startCol; c <= endCol; c++) {
        const styleKey = `${r},${c}`
        if (!currentSheetStyles.value[styleKey]) {
          currentSheetStyles.value[styleKey] = {}
        }
        currentSheetStyles.value[styleKey].bgColor = currentFillColor.value
      }
    }
    emitChange()
  }
}

function clearFillColor() {
  if (selectedCell.value) {
    const { row, col } = selectedCell.value
    const styleKey = `${row},${col}`
    if (currentSheetStyles.value[styleKey]) {
      delete currentSheetStyles.value[styleKey].bgColor
      if (Object.keys(currentSheetStyles.value[styleKey]).length === 0) {
        delete currentSheetStyles.value[styleKey]
      }
    }
    emitChange()
  }
  
  if (selectedRange.value) {
    const { startRow, startCol, endRow, endCol } = selectedRange.value
    for (let r = startRow; r <= endRow; r++) {
      for (let c = startCol; c <= endCol; c++) {
        const styleKey = `${r},${c}`
        if (currentSheetStyles.value[styleKey]) {
          delete currentSheetStyles.value[styleKey].bgColor
          if (Object.keys(currentSheetStyles.value[styleKey]).length === 0) {
            delete currentSheetStyles.value[styleKey]
          }
        }
      }
    }
    emitChange()
  }
}

function applyBorder(position) {
  const borderConfig = {
    style: currentBorderStyle.value,
    color: currentBorderColor.value
  }
  
  const applyToCell = (r, c, pos) => {
    const styleKey = `${r},${c}`
    if (!currentSheetStyles.value[styleKey]) {
      currentSheetStyles.value[styleKey] = {}
    }
    if (!currentSheetStyles.value[styleKey].border) {
      currentSheetStyles.value[styleKey].border = {}
    }
    currentSheetStyles.value[styleKey].border[pos] = { ...borderConfig }
  }
  
  if (selectedCell.value) {
    const { row, col } = selectedCell.value
    if (position === 'all') {
      ['top', 'bottom', 'left', 'right'].forEach(p => applyToCell(row, col, p))
    } else {
      applyToCell(row, col, position)
    }
    emitChange()
  }
  
  if (selectedRange.value) {
    const { startRow, startCol, endRow, endCol } = selectedRange.value
    
    for (let r = startRow; r <= endRow; r++) {
      for (let c = startCol; c <= endCol; c++) {
        if (position === 'all') {
          ['top', 'bottom', 'left', 'right'].forEach(p => applyToCell(r, c, p))
        } else if (position === 'top' && r === startRow) {
          applyToCell(r, c, 'top')
        } else if (position === 'bottom' && r === endRow) {
          applyToCell(r, c, 'bottom')
        } else if (position === 'left' && c === startCol) {
          applyToCell(r, c, 'left')
        } else if (position === 'right' && c === endCol) {
          applyToCell(r, c, 'right')
        }
      }
    }
    emitChange()
  }
}

function clearBorders() {
  const clearFromCell = (r, c) => {
    const styleKey = `${r},${c}`
    if (currentSheetStyles.value[styleKey]) {
      delete currentSheetStyles.value[styleKey].border
      if (Object.keys(currentSheetStyles.value[styleKey]).length === 0) {
        delete currentSheetStyles.value[styleKey]
      }
    }
  }
  
  if (selectedCell.value) {
    const { row, col } = selectedCell.value
    clearFromCell(row, col)
    emitChange()
  }
  
  if (selectedRange.value) {
    const { startRow, startCol, endRow, endCol } = selectedRange.value
    for (let r = startRow; r <= endRow; r++) {
      for (let c = startCol; c <= endCol; c++) {
        clearFromCell(r, c)
      }
    }
    emitChange()
  }
}

function switchSheet() {
  emitChange()
}

function handleKeyDown(event) {
  if (editingCell.value) return
  
  if (!selectedCell.value) {
    selectedCell.value = { row: 0, col: 0 }
    return
  }
  
  const { row, col } = selectedCell.value
  let newRow = row
  let newCol = col
  
  switch (event.key) {
    case 'ArrowUp':
      if (row > 0) newRow = row - 1
      event.preventDefault()
      break
    case 'ArrowDown':
      if (row < currentSheetData.value.length - 1) newRow = row + 1
      event.preventDefault()
      break
    case 'ArrowLeft':
      if (col > 0) newCol = col - 1
      event.preventDefault()
      break
    case 'ArrowRight':
      if (col < (currentSheetData.value[0]?.length - 1 || 0)) newCol = col + 1
      event.preventDefault()
      break
    case 'Enter':
      startEditing(row, col)
      event.preventDefault()
      break
    case 'Delete':
    case 'Backspace':
      currentSheetData.value[row][col] = ''
      emitChange()
      event.preventDefault()
      break
  }
  
  if (newRow !== row || newCol !== col) {
    selectedCell.value = { row: newRow, col: newCol }
    selectedRange.value = null
    emit('cursor-change', newRow)
  }
}

function handleGlobalMouseMove(event) {
  if (!isSelecting.value) return
  
  const target = document.elementFromPoint(event.clientX, event.clientY)
  if (target) {
    const cell = target.closest('.cell')
    if (cell) {
      const row = parseInt(cell.dataset.row, 10)
      const col = parseInt(cell.dataset.col, 10)
      if (!isNaN(row) && !isNaN(col)) {
        updateSelection(row, col)
      }
    }
  }
}

function handleGlobalMouseUp() {
  endSelection()
}

onMounted(() => {
  window.addEventListener('keydown', handleKeyDown)
  window.addEventListener('mousemove', handleGlobalMouseMove)
  window.addEventListener('mouseup', handleGlobalMouseUp)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown)
  window.removeEventListener('mousemove', handleGlobalMouseMove)
  window.removeEventListener('mouseup', handleGlobalMouseUp)
})
</script>

<style scoped>
.excel-editor {
  display: flex;
  flex-direction: column;
  height: 100%;
  background-color: #1e1e1e;
  color: #e0e0e0;
}

.excel-toolbar {
  display: flex;
  align-items: center;
  padding: 8px 12px;
  background-color: #252526;
  border-bottom: 1px solid #3c3c3c;
  gap: 8px;
  flex-wrap: wrap;
}

.toolbar-group {
  display: flex;
  align-items: center;
  gap: 4px;
}

.toolbar-divider {
  width: 1px;
  height: 24px;
  background-color: #3c3c3c;
  margin: 0 8px;
}

.toolbar-btn {
  padding: 6px 12px;
  background-color: #2a2a2a;
  border: 1px solid #3c3c3c;
  border-radius: 4px;
  color: #e0e0e0;
  cursor: pointer;
  font-size: 12px;
  transition: all 0.2s;
}

.toolbar-btn:hover:not(:disabled) {
  background-color: #3a3a3a;
  border-color: #4ecdc4;
}

.toolbar-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.toolbar-btn.danger {
  background-color: rgba(220, 53, 69, 0.1);
  border-color: rgba(220, 53, 69, 0.3);
}

.toolbar-btn.danger:hover:not(:disabled) {
  background-color: rgba(220, 53, 69, 0.2);
  border-color: #dc3545;
}

.toolbar-label {
  font-size: 12px;
  color: #858585;
  margin-right: 4px;
}

.toolbar-select {
  padding: 5px 8px;
  background-color: #2a2a2a;
  border: 1px solid #3c3c3c;
  border-radius: 4px;
  color: #e0e0e0;
  font-size: 12px;
  cursor: pointer;
}

.toolbar-select:hover {
  border-color: #4ecdc4;
}

.color-picker {
  width: 32px;
  height: 24px;
  padding: 0;
  border: 1px solid #3c3c3c;
  border-radius: 4px;
  cursor: pointer;
  background: none;
}

.border-buttons {
  display: flex;
  gap: 2px;
}

.excel-container {
  flex: 1;
  overflow: auto;
  position: relative;
}

.excel-table {
  border-collapse: collapse;
  width: auto;
  min-width: 100%;
}

.excel-table th,
.excel-table td {
  border: 1px solid #3c3c3c;
  padding: 0;
  position: relative;
}

.row-header-cell,
.col-header-cell {
  background-color: #252526;
  color: #858585;
  font-size: 12px;
  font-weight: normal;
  text-align: center;
  min-width: 40px;
  width: 40px;
  height: 24px;
  user-select: none;
  cursor: pointer;
}

.row-header-cell:hover,
.col-header-cell:hover {
  background-color: #2a2a2a;
  color: #e0e0e0;
}

.row-header-cell.selected,
.col-header-cell.selected {
  background-color: rgba(78, 205, 196, 0.2);
  color: #4ecdc4;
}

.corner-cell {
  background-color: #2d2d30;
  border-right: 1px solid #3c3c3c;
  border-bottom: 1px solid #3c3c3c;
}

.cell {
  background-color: #1e1e1e;
  color: #e0e0e0;
  font-size: 13px;
  min-width: 80px;
  width: 80px;
  height: 24px;
  padding: 2px 6px;
  text-align: left;
  cursor: cell;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  box-sizing: border-box;
  user-select: none;
  -webkit-user-select: none;
}

.cell:hover {
  background-color: #252526;
}

.cell.selected {
  border: 2px solid #4ecdc4 !important;
  background-color: rgba(78, 205, 196, 0.1);
}

.cell.in-range {
  background-color: rgba(78, 205, 196, 0.05);
}

.cell.hidden-cell {
  display: none;
}

.cell-input {
  width: 100%;
  height: 100%;
  border: none;
  background-color: transparent;
  color: #e0e0e0;
  font-size: 13px;
  padding: 2px 6px;
  box-sizing: border-box;
  outline: none;
}

.excel-statusbar {
  display: flex;
  align-items: center;
  padding: 4px 12px;
  background-color: #0078d4;
  color: white;
  font-size: 12px;
}

.statusbar-spacer {
  flex: 1;
}
</style>
