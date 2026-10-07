.pragma library
function group(rows,query,onlyLive) {
    const q=String(query || "").toLowerCase().trim(),groups=Object.create(null)
    rows.filter(row=>(!onlyLive || row.active) && (!q || (row.app+" "+row.title+" "+row.body).toLowerCase().includes(q))).slice().reverse().forEach(row=>{
        if(!groups[row.appKey])groups[row.appKey]={app:row.app,key:row.appKey,rows:[],latest:row.created}
        groups[row.appKey].rows.push(row)
    })
    return Object.values(groups).sort((a,b)=>b.latest-a.latest)
}
