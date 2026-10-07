.pragma library

// Suggestions use declared goals and recorded job state. Building them performs no action.
function build(context, base) {
    const paths=base.slice()
    const mission=String(context.missionName || "Home")
    paths[0]=Object.assign({},paths[0],{sub:"Current mission · "+mission})
    paths[1]={kind:"cmd",title:"This mission’s windows",commandId:"context:windows",contextSource:"current mission",sub:context.windowCount+" windows · "+mission,route:"windows"}
    const waiting=(context.jobs || []).find(job=>(job.pending || []).length>0)
    const result=(context.jobs || []).find(job=>job.status==="done" && job.artifact)
    if (waiting) paths[4]={kind:"cmd",title:"Review a decision",commandId:"context:decision",contextSource:"pending decision",sub:"Pending decision · "+(waiting.title || waiting.id),route:"decision",jobId:waiting.id}
    else if (result) paths[4]={kind:"cmd",title:"Review a result",commandId:"context:result",contextSource:"saved result",sub:"Saved result · "+(result.title || result.id),route:"result",jobId:result.id,requiresOnline:true}
    const goal=String(context.goal || "").trim()
    if (goal) paths[5]={kind:"ask",title:"Plan the next step",contextSource:"mission goal",sub:"From mission goal · "+goal,request:"For mission "+JSON.stringify(mission)+", the declared goal is "+JSON.stringify(goal)+". Suggest one concrete next step. Explain the suggestion; do not execute any actions."}
    return paths
}
