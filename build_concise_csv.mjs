import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook} from '@oai/artifact-tool';

const outputDir=process.argv[2];
const {headers,rows}=JSON.parse(await fs.readFile(path.join(outputDir,'csv_data.json'),'utf8'));
const wb=Workbook.create();
const sheet=wb.worksheets.add('Image comparisons');
const matrix=[headers,...rows.map(row=>row.map((v,i)=>i===3?null:v))];
sheet.getRangeByIndexes(0,0,matrix.length,headers.length).values=matrix;
sheet.getRangeByIndexes(1,3,rows.length,1).formulas=rows.map(row=>[row[3]]);
wb.recalculate();
const values=sheet.getRangeByIndexes(0,0,matrix.length,headers.length).values;
const formulas=sheet.getRangeByIndexes(0,0,matrix.length,headers.length).formulas;
const escapeCSV=value=>`"${String(value??'').replaceAll('"','""')}"`;
const csv=values.map((row,r)=>row.map((value,c)=>escapeCSV(formulas[r]?.[c]||value)).join(',')).join('\r\n')+'\r\n';
// The public Artifact Tool surface supplies CSV import, but no CSV export.
// Serialize the authored values/formulas as RFC 4180 CSV, preserving hyperlink formulas.
await fs.writeFile(path.join(outputDir,'image_comparisons.csv'),'\uFEFF'+csv,'utf8');
console.log((await wb.inspect({kind:'region',sheetId:'Image comparisons',range:'A1:D4',maxChars:1200,tableMaxRows:4,tableMaxCols:4})).ndjson);
console.log(`Saved ${rows.length} comparison rows and ${headers.length} columns.`);
