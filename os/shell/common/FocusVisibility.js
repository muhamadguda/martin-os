.pragma library
function reveal(item) {
    for(let viewport=item.parent;viewport;viewport=viewport.parent) {
        if(typeof viewport.contentY!=="number" || typeof viewport.contentHeight!=="number")continue
        const point=item.mapToItem(viewport,0,0),origin=viewport.originY || 0
        if(point.y<0)viewport.contentY=Math.max(origin,viewport.contentY+point.y)
        else if(point.y+item.height>viewport.height)viewport.contentY=Math.min(origin+Math.max(0,viewport.contentHeight-viewport.height),viewport.contentY+point.y+item.height-viewport.height)
        break
    }
}
