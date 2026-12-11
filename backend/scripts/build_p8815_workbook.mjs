// Run with the bundled @oai/artifact-tool available via NODE_PATH/module junction.
import fs from 'node:fs/promises';
import path from 'node:path';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const output = path.resolve(process.argv[2] ?? 'examples/synthetic-p8815');
const specs = JSON.parse(await fs.readFile(path.join(output, 'workbook-source.json'), 'utf8'));
const workbook = Workbook.create();
const previews = path.resolve('artifacts/p8815-previews');
await fs.mkdir(previews, { recursive: true });
function column(n) {
  let label = '';
  for (; n; n = Math.floor((n - 1) / 26)) label = String.fromCharCode(65 + (n - 1) % 26) + label;
  return label;
}
for (let index = 0; index < specs.length; index++) {
  const spec = specs[index];
  const sheet = workbook.worksheets.add(spec.name);
  const width = Math.max(...spec.rows.map(row => row.length));
  const last = column(width);
  const count = spec.rows.length;
  const range = sheet.getRange(`A1:${last}${count}`);
  range.values = spec.rows.map(row => [...row, ...Array(width - row.length).fill(null)]);
  range.format = {
    font: { name: 'Helvetica Neue', size: 10, color: '#17324D' },
    wrapText: true, verticalAlignment: 'center', columnWidthPx: 145, rowHeight: 38,
  };
  sheet.showGridLines = false;
  sheet.freezePanes.freezeRows(spec.kind === 'form' ? 9 : index >= 5 && index <= 6 ? 5 : 2);
  if (spec.kind === 'form') {
    sheet.getRange(`A1:J${count}`).format.columnWidthPx = 64;
    sheet.getRange(`A1:A${count}`).format.columnWidthPx = 18;
    for (const row of [3, 8, 9, 20, 33]) {
      sheet.getRange(`B${row}:J${row}`).format.fill = '#E6F3F5';
      sheet.getRange(`B${row}:J${row}`).format.font.bold = true;
    }
    for (let row = 9; row <= count; row++) {
      if (row >= 34 && row <= 49) {
        sheet.mergeCells(`B${row}:D${row}`);
        sheet.mergeCells(`E${row}:G${row}`);
      } else {
        sheet.mergeCells(`B${row}:D${row}`);
        sheet.mergeCells(`E${row}:J${row}`);
      }
    }
    sheet.mergeCells('D3:J3');
    sheet.mergeCells('B8:J8');
    for (const r of [4, 5]) { sheet.mergeCells(`D${r}:E${r}`); sheet.mergeCells(`F${r}:J${r}`); }
    for (const r of [6, 7]) { sheet.mergeCells(`D${r}:E${r}`); sheet.mergeCells(`F${r}:G${r}`); sheet.mergeCells(`H${r}:I${r}`); }
    sheet.getRange('D3:J3').format.rowHeight = 48;
    sheet.getRange('B14:J14').format.rowHeight = 145;
    sheet.getRange('B31:J31').format.rowHeight = 65;
    sheet.getRange('B57:J57').format.rowHeight = 55;
  } else if (spec.kind === 'verification') {
    sheet.mergeCells('A1:B1');
    sheet.getRange(`A1:A${count}`).format.columnWidthPx = 170;
    sheet.getRange(`B1:B${count}`).format.columnWidthPx = 760;
    sheet.getRange(`A1:B${count}`).format.rowHeight = 38;
    sheet.getRange(`A${count}:B${count}`).format.rowHeight = 130;
  } else {
    sheet.getRange(`A1:${last}${index === 0 ? 1 : index >= 5 ? 5 : 2}`).format.fill = '#E6F3F5';
    sheet.getRange(`A1:${last}${index === 0 ? 1 : 2}`).format.font.bold = true;
    if (index === 0) {
      sheet.getRange(`A1:Q${count}`).format.columnWidthPx = 160;
      sheet.getRange('D1:H3').format.columnWidthPx = 260;
      sheet.getRange('A1:Q1').format.rowHeight = 90;
      sheet.getRange('A2:Q3').format.rowHeight = 185;
    } else if (index === 3 || index === 4) {
      sheet.getRange('A2:AV2').format.rowHeight = 105;
      sheet.getRange(`A4:AV${count}`).format.rowHeight = 48;
      for (let r = 4; r <= count; r++) {
        sheet.mergeCells(`B${r}:H${r}`);
        sheet.mergeCells(`A${r}:A${r}`);
      }
    } else {
      sheet.getRange('A2:V3').format.rowHeight = 65;
      sheet.mergeCells(`B${count}:H${count}`);
    }
  }
  // Every tab has an explicit synthetic marker, including the compact DCS extracts.
  const image = await workbook.render({ sheetName: spec.name,
    range: spec.kind === 'form' ? 'A3:J19' : spec.kind === 'verification' ? 'A1:B14' :
      index === 0 ? 'A1:H3' : index < 5 ? 'A1:J5' : 'A1:H10', scale: 1, format: 'png' });
  await fs.writeFile(path.join(previews, `sheet-${index + 1}.png`),
    new Uint8Array(await image.arrayBuffer()));
}
workbook.recalculate();
const exported = await SpreadsheetFile.exportXlsx(workbook);
await exported.save(path.join(output, 'SYNTHETIC-P8815-Complaint.xlsx'));
console.log('Exported eight-sheet synthetic complaint workbook and eight sheet previews.');
