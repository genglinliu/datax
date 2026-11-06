import fs from 'node:fs/promises';
import path from 'node:path';
import {Workbook} from '@oai/artifact-tool';

const run=path.resolve(process.argv[2]);
for(const name of ['paired_results','image_results']){
  const {headers,rows}=JSON.parse(await fs.readFile(path.join(run,name+'_csv_data.json'),'utf8'));
  const workbook=Workbook.create();
  const sheet=workbook.worksheets.add('Results');
  const formulaColumns=headers.flatMap((h,i)=>h.startsWith('open_')?[i]:[]);
  const matrix=[headers,...rows.map(row=>row.map((value,c)=>formulaColumns.includes(c)?null:value))];
  sheet.getRangeByIndexes(0,0,matrix.length,headers.length).values=matrix;
  for(const c of formulaColumns)sheet.getRangeByIndexes(1,c,rows.length,1).formulas=rows.map(r=>[r[c]]);
  sheet.freezePanes.freezeRows(1);
  workbook.recalculate();
  const values=sheet.getRangeByIndexes(0,0,matrix.length,headers.length).values;
  const formulas=sheet.getRangeByIndexes(0,0,matrix.length,headers.length).formulas;
  const escapeCSV=v=>'"'+String(v??'').replaceAll('"','""')+'"';
  // CSV export is absent from the public API; serialize authored cells as RFC 4180.
  const output=values.map((row,r)=>row.map((value,c)=>escapeCSV(formulas[r]?.[c]||value)).join(',')).join('\r\n')+'\r\n';
  await fs.writeFile(path.join(run,'exports',name+'.csv'),'\uFEFF'+output);
  console.log((await workbook.inspect({kind:'region',sheetId:'Results',range:'A1:D3',maxChars:900,tableMaxRows:3,tableMaxCols:4})).ndjson);
  console.log(JSON.stringify({file:name+'.csv',rows:rows.length,columns:headers.length}));
}
