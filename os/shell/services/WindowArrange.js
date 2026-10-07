.pragma library

function grid(count, screen) {
    if (!count || !screen) return []
    const area={x:screen.x+16,y:screen.y+46,w:screen.width-32,h:screen.height-136}
    const columns=Math.max(1,Math.min(count,Math.ceil(Math.sqrt(count*area.w/area.h)),Math.floor((area.w+12)/242)))
    const rows=Math.ceil(count/columns)
    const w=Math.floor((area.w-12*(columns-1))/columns),h=Math.floor((area.h-12*(rows-1))/rows)
    if(w<230 || h<120)return []
    return Array.from({length:count},(_,i)=>({at:[area.x+(i%columns)*(w+12),area.y+Math.floor(i/columns)*(h+12)],size:[w,h]}))
}
function unchanged(current, recorded) {
    return !!current && current.monitor===recorded.monitor && current.pid===recorded.pid && current.workspace.id===recorded.workspace.id && current.floating===recorded.floating && current.fullscreen===recorded.fullscreen && current.at.every((v,i)=>Math.abs(v-recorded.at[i])<=4) && current.size.every((v,i)=>Math.abs(v-recorded.size[i])<=4)
}
