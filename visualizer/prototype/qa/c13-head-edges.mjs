// Use the same browser, source tree and output directory as the C13 matrix.
export async function headEdges({openTab,resultFile,version}) {
  const receipt={browser:version,utc:new Date().toISOString(),rows:[],failures:[]};
  let tab;
  try {
    tab=await openTab({sound:false});
    receipt.rows=await tab.js("import('./qa/head-crossfade.js').then(m=>m.checkHeadCrossfade())");
    const keys=new Set(receipt.rows.map(row=>[row.character,row.view,row.weight].join('/')));
    for (const character of ['pixel','nexus']) {
      for (const view of ['left','right','working','thinking']) {
        for (const weight of [.5,.999]) {
          const key=[character,view,weight].join('/');
          if (!keys.delete(key)) receipt.failures.push('Missing head comparison '+key);
        }
      }
    }
    if (receipt.rows.length!==16 || keys.size) receipt.failures.push('Unexpected head comparison population');
    receipt.failures.push(...tab.errors);
  } catch (error) {
    receipt.failures.push(error.message);
  } finally {
    if (tab) await tab.close();
  }
  await resultFile('head-crossfade.json',receipt);
  return receipt.failures.length;
}
