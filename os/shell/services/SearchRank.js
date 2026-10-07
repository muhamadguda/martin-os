.pragma library

function normalize(value) {
    return String(value || "").normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]+/gu," ").trim()
}
function query(value) {
    return normalize(value).replace(/^(hey )?(martin )?(please )?(can you |could you |would you )?/,"").replace(/ please$/,"")
}
function score(value,names,description) {
    const q=query(value)
    if (!q) return 0
    const labels=(names || []).map(normalize).filter(n=>!!n)
    if (labels[0]===q) return 100
    if (labels.includes(q)) return 95
    const words=q.split(/\s+/)
    if (labels.some(n=>words.every(w=>n.split(/\s+/).includes(w)))) return 80
    if (labels.some(n=>n.startsWith(q))) return 75
    if (labels.some(n=>words.every(w=>n.split(/\s+/).some(t=>t.startsWith(w))))) return 60
    if (labels.some(n=>n.includes(q))) return 45
    const hay=normalize(labels.join(" ")+" "+(description || ""))
    return words.every(w=>hay.includes(w)) ? 20 : 0
}
function appId(value) {return String(value || "").replace(/\.desktop$/,"")}
function identity(item) {
    if(item.resourceId)return "resource:"+item.resourceId
    if (item.kind==="app") return "app:"+appId(item.entry.id)
    if (item.catalogRow && item.catalogRow.id.startsWith("app:")) return "app:"+appId(item.catalogRow.id.slice(4))
    if (item.commandId || item.catalogRow) return "cmd:"+(item.commandId || item.catalogRow.id)
    if (item.kind==="mission") return "mission:"+(item.ws.id===0 ? item.ws.name : item.ws.id)
    return item.kind+":"+normalize(item.title)
}
function order(items,value) {
    const priority={app:0,cmd:1,mission:2,file:3,memory:4,output:5}
    const ranked=items.map((item,index)=>({item:item,index:index,score:item.matchScore || score(value,[item.title].concat(item.aliases || [],item.catalogRow ? item.catalogRow.names : []),item.sub)}))
        .sort((a,b)=>b.score-a.score || (priority[a.item.kind] ?? 6)-(priority[b.item.kind] ?? 6) || a.index-b.index)
    const seen={}
    return ranked.filter(row=>{const key=identity(row.item);if(seen[key])return false;seen[key]=true;return true}).map(row=>row.item)
}
