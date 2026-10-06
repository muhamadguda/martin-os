pragma ComponentBehavior: Bound
import QtQuick
import ".."

Item {
    id: bg
    property string realm: Theme.id
    property color accent: Theme.accent
    Rectangle { anchors.fill: parent; color: Theme.bg }
    Image {
        anchors.fill: parent
        source: Theme.dir ? "file://" + Theme.dir + "/wallpaper/" + Theme.t.wallpaper : ""
        fillMode: Image.PreserveAspectCrop; sourceSize.width: 1920; asynchronous: true
        opacity: bg.realm === "monolith" ? 0.12 : bg.realm === "solace" ? 0.48 : 0.32
    }
    Rectangle { anchors.fill: parent; color: Theme.bg; opacity: bg.realm === "solace" ? 0.24 : 0.40 }
    Canvas {
        id: art
        anchors.fill: parent
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        Connections { target: bg; function onRealmChanged() { art.requestPaint() } function onAccentChanged() { art.requestPaint() } }
        onPaint: {
            const g = getContext("2d"); g.reset()
            g.strokeStyle = bg.accent; g.fillStyle = bg.accent
            if (bg.realm === "atlas") {
                g.globalAlpha=0.12;g.lineWidth=1
                for(let n=0;n<8;n++){g.beginPath();for(let x=0;x<width;x+=12){const y=height*(0.22+n*0.08)+Math.sin(x/160+n*0.7)*35;x===0 ? g.moveTo(x,y) : g.lineTo(x,y)}g.stroke()}
            } else if(bg.realm==="tide") {
                g.globalAlpha=0.11;g.lineWidth=1
                for(let n=0;n<5;n++){g.beginPath();for(let x=0;x<width;x+=12){const y=height*(0.62+n*0.07)+Math.sin(x/240+n)*20;x===0 ? g.moveTo(x,y) : g.lineTo(x,y)}g.stroke()}
            } else if(bg.realm==="observatory") {
                g.globalAlpha=0.16;g.lineWidth=1;const x=width/2,y=height*0.45,r=Math.min(width,height)*0.32
                for(let n=0;n<3;n++){const rr=r+n*30;g.beginPath();g.ellipse(x-rr,y-rr,rr*2,rr*2);g.stroke()}
                g.globalAlpha=0.7
                for(let n=0;n<7;n++){const a=n*Math.PI*2/7;g.beginPath();g.ellipse(x+Math.cos(a)*r-2,y+Math.sin(a)*r-2,4,4);g.fill()}
            } else if (bg.realm === "halo") {
                g.globalAlpha = 0.15; g.lineWidth = 1
                const x = width * 0.5, y = height * 0.48, r = Math.min(width, height) * 0.31
                for (let n = 0; n < 3; n++) { const rr = r+n*36; g.beginPath(); g.ellipse(x-rr,y-rr,rr*2,rr*2); g.stroke() }
            } else if (bg.realm === "monolith") {
                g.globalAlpha = 0.12
                for (let x = 28; x < width; x += 28) for (let y = 28; y < height; y += 28) g.fillRect(x,y,1.5,1.5)
                g.globalAlpha = 0.85; g.fillRect(width*0.10,height*0.16,2,height*0.68)
            } else if (bg.realm === "vanguard") {
                g.globalAlpha = 0.07
                for (let y = 0; y < height; y += 4) g.fillRect(0,y,width,1)
                g.globalAlpha = 0.6; g.lineWidth = 1
                const m = 32, k = 32; g.beginPath()
                g.moveTo(m,m+k); g.lineTo(m,m); g.lineTo(m+k,m)
                g.moveTo(width-m-k,m); g.lineTo(width-m,m); g.lineTo(width-m,m+k)
                g.moveTo(m,height-m-k); g.lineTo(m,height-m); g.lineTo(m+k,height-m)
                g.moveTo(width-m-k,height-m); g.lineTo(width-m,height-m); g.lineTo(width-m,height-m-k); g.stroke()
            }
        }
    }
}
