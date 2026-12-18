import React, { useEffect, useState } from 'react';
import LegalRagPanel from './LegalRagPanel.jsx';
import './styles.css';

export default function App() {
  const [legalOpen,setLegalOpen] = useState(false);
  const [autoRun,setAutoRun] = useState(0);
  useEffect(()=>{ const ready=()=>{setAutoRun(k=>k+1);setLegalOpen(true)}; window.addEventListener('land-measure-legal-ready',ready); return ()=>window.removeEventListener('land-measure-legal-ready',ready); },[]);
  useEffect(() => {
    if (window.__LAND_MEASURE_PRO_LOADED__) return;
    window.__LAND_MEASURE_PRO_LOADED__ = true;

    const script = document.createElement('script');
    script.src = '/landMeasureCore.js';
    script.async = false;
    document.body.appendChild(script);
  }, []);

  return (
    <main className="bg-gray-100 relative text-gray-800">


<div id="map"></div>
<button onClick={() => setLegalOpen(true)} style={{position:'fixed',top:16,left:16,zIndex:2700,padding:'10px 18px',background:'#163659',color:'#fff',border:'1px solid #c2d0e0',borderRadius:10,fontWeight:700,boxShadow:'0 3px 12px #16365933'}}>Legal RAG</button>
{legalOpen && <LegalRagPanel key={autoRun} autoRun={autoRun>0} onClose={() => {setLegalOpen(false);setAutoRun(0)}} />}

<div className="fixed top-6 left-1/2 transform -translate-x-1/2 z-[2000] bg-gray-900 text-white px-6 py-3 rounded-full shadow-lg font-medium text-sm flex items-center space-x-3" id="message-box">
<i className="fas fa-info-circle text-blue-400"></i>
<span id="message-text">Message goes here</span>
</div>

{/* Bottom loading bar for landuse/planning check */}
<div
  id="planning-progress-panel"
  className="hidden fixed bottom-4 left-1/2 -translate-x-1/2 z-[2600] w-[calc(100%-2rem)] max-w-3xl bg-white/95 backdrop-blur border border-blue-200 shadow-2xl rounded-2xl p-4"
>
  <div className="flex items-center justify-between gap-3 mb-2">
    <div className="flex items-center gap-2 min-w-0">
      <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-blue-100 text-blue-700">
        <i className="fas fa-spinner fa-spin"></i>
      </span>
      <div className="min-w-0">
        <div className="text-sm font-bold text-slate-800">กำลังตรวจสอบการใช้งาน</div>
        <div id="planning-progress-message" className="text-xs text-slate-500 truncate">กำลังเริ่มประมวลผล...</div>
      </div>
    </div>
    <span id="planning-progress-percent" className="text-sm font-extrabold text-blue-700">0%</span>
  </div>
  <div className="h-3 w-full overflow-hidden rounded-full bg-blue-100">
    <div id="planning-progress-bar" className="h-full w-0 rounded-full bg-gradient-to-r from-blue-500 to-cyan-400 transition-all duration-300"></div>
  </div>
</div>

{/* Result panel shown after API data is ready */}
<div
  id="planning-result-panel"
  className="hidden fixed bottom-24 left-1/2 -translate-x-1/2 z-[2550] w-[calc(100%-2rem)] max-w-5xl max-h-[66vh] overflow-hidden bg-white border border-slate-200 rounded-2xl shadow-2xl"
>
  <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-slate-100 bg-white/95 backdrop-blur px-5 py-4">
    <div>
      <h2 className="text-base font-extrabold text-slate-800 flex items-center gap-2">
        <i className="fas fa-clipboard-check text-emerald-600"></i> ผลการตรวจสอบการใช้งาน
      </h2>
      <p id="planning-result-source" className="text-xs font-semibold text-slate-500 mt-1"></p>
    </div>
    <div className="flex items-center gap-2">
      <button
        id="planning-export-pdf-btn"
        className="hidden h-9 px-3 rounded-xl bg-red-50 hover:bg-red-100 text-red-700 border border-red-200 transition-colors text-xs font-bold"
        onClick={() => window.exportPlanningPdf && window.exportPlanningPdf()}
        title="ส่งออกสรุปเป็น PDF ขนาด A4 จำนวน 2 หน้า"
      >
        <i className="fas fa-file-pdf mr-1"></i> Export PDF
      </button>
      <button
        className="h-9 w-9 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-600 transition-colors"
        onClick={() => window.togglePlanningResultPanel && window.togglePlanningResultPanel()}
        title="ย่อ/ขยายผลลัพธ์"
      >
        <i id="planning-result-collapse-icon" className="fas fa-chevron-down"></i>
      </button>
      <button
        className="h-9 w-9 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-600 transition-colors"
        onClick={() => document.getElementById('planning-result-panel')?.classList.add('hidden')}
        title="ปิดผลลัพธ์"
      >
        <i className="fas fa-times"></i>
      </button>
    </div>
  </div>
  <div id="planning-result-content" className="max-h-[calc(66vh-74px)] overflow-y-auto p-5"></div>
</div>


<div className="hidden fixed inset-0 z-[900] pointer-events-none" id="three-overlay">
<div className="absolute inset-0 bg-transparent overflow-hidden" id="3d-container">
<div className="absolute hidden bg-gray-900/90 text-white font-bold px-5 py-3 rounded-xl border-2 border-white shadow-[0_0_15px_rgba(0,0,0,0.55)] transform -translate-x-1/2 -translate-y-1/2 pointer-events-none transition-all duration-75 text-lg md:text-2xl z-20" id="building-label">
                4 ชั้น (14.0 ม.)
            </div>
<div className="absolute top-4 right-4 z-30 glass-panel text-white rounded-2xl w-72 pointer-events-auto overflow-hidden" id="camera-control-panel">
<div className="flex items-center justify-between px-4 py-3 border-b border-slate-500/30">
<h3 className="font-bold text-base"><i className="fas fa-video mr-2 text-cyan-300"></i>ควบคุมมุมกล้อง 3D</h3>
<button className="w-8 h-8 rounded-lg bg-slate-700 hover:bg-slate-600 transition-colors" onClick={() => window.toggleCameraControlPanel()} title="ย่อ/ขยายแถบควบคุม">
<i className="fas fa-chevron-up" id="camera-control-chevron"></i>
</button>
</div>
<div className="p-4 space-y-4" id="camera-control-body">
<div>
<label className="block text-xs font-semibold text-slate-300 mb-1">เลือกมุมมอง</label>
<select className="w-full bg-slate-900/90 border border-slate-500 text-white rounded-lg px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-cyan-400" id="cameraPreset" onChange={(e) => window.applyCameraPreset(e.target.value)}>
<option value="iso">ISO / Isometric</option>
<option value="bird">Bird Eye</option>
<option value="front">Front View</option>
<option value="side">Side View</option>
<option value="perspective">Perspective</option>
</select>
</div>
<div>
<div className="flex items-center justify-between mb-1">
<label className="text-xs font-semibold text-slate-300">หมุนมุมกล้องรอบที่ดิน</label>
<span className="text-xs text-cyan-300 font-bold" id="camera-angle-value">315°</span>
</div>
<input className="w-full accent-cyan-400" id="cameraAngle" max="360" min="0" onInput={(e) => window.setCameraAngleFromInput(e.target.value)} step="1" type="range" defaultValue="315"/>
</div>
<div className="grid grid-cols-2 gap-2">
<button className="bg-slate-700 hover:bg-slate-600 rounded-lg py-2 text-sm font-semibold" onClick={() => window.rotateBuilding(-10)}>
<i className="fas fa-undo"></i> หมุนตึกซ้าย
                        </button>
<button className="bg-slate-700 hover:bg-slate-600 rounded-lg py-2 text-sm font-semibold" onClick={() => window.rotateBuilding(10)}>
                            หมุนตึกขวา <i className="fas fa-redo"></i>
</button>
</div>
<div className="space-y-1 text-xs text-slate-300 border-t border-slate-500/30 pt-3">
<p><i className="fas fa-mouse mr-2"></i>ลากเมาส์ซ้าย: หมุนมุมมอง</p>
<p><i className="fas fa-compress-arrows-alt mr-2"></i>ล้อเมาส์: ซูม</p>
<p><i className="fas fa-ban mr-2 text-amber-300"></i>ล็อกไม่ให้กล้องลงใต้แผนที่</p>
</div>
<button className="w-full bg-red-600 hover:bg-red-700 text-white px-4 py-2 rounded-lg shadow-lg text-sm font-semibold" onClick={() => window.close3DModel()}>
<i className="fas fa-times mr-1"></i> ปิด 3D
                    </button>
</div>
</div>
<div className="absolute bottom-6 left-1/2 -translate-x-1/2 z-30 glass-panel text-white px-5 py-3 rounded-xl text-sm font-semibold pointer-events-none">
                โหมด: <span className="text-green-400">3D</span>   |   หมุนโมเดลบนที่ดินด้วยเมาส์
            </div>
</div>
</div>

<div className="controls-panel absolute bottom-0 left-0 w-full md:bottom-6 md:right-6 md:left-auto md:w-96 md:top-auto bg-white md:rounded-2xl shadow-2xl flex flex-col border border-gray-100 rounded-t-3xl transition-transform duration-300 z-[1000]">

<div className="p-5 border-b border-gray-100 bg-gradient-to-r from-blue-600 to-blue-800 md:rounded-t-2xl rounded-t-3xl text-white flex justify-between items-center cursor-pointer" onClick={() => window.togglePanel()}>
<div>
<h1 className="text-xl font-bold flex items-center gap-2">
<i className="fas fa-map-marked-alt"></i> Land Measure Pro — Google Map
                </h1>
<p className="text-xs text-blue-100 mt-1 opacity-90">Draw polygons for land area, lines for roads.</p>
</div>
<button className="text-white hover:text-blue-200 focus:outline-none transition-transform duration-300" id="minimize-btn">
<i className="fas fa-chevron-down text-xl"></i>
</button>
</div>

<div className="transition-all duration-300" id="panel-body">
<div className="p-5 space-y-5">

<div className="flex gap-2">
<button className="bg-gray-100 hover:bg-gray-200 text-gray-700 border border-gray-200 rounded-lg px-3 py-2 transition-colors" onClick={() => window.getCurrentLocation && window.getCurrentLocation(false)} title="ตำแหน่งปัจจุบัน">
<i className="fas fa-crosshairs"></i>
</button>
<button className="bg-gray-100 hover:bg-gray-200 text-gray-700 border border-gray-200 rounded-lg px-3 py-2 transition-colors" onClick={() => window.refreshCurrentMapTiles()} title="รีเฟรชแผนที่ปัจจุบัน">
<i className="fas fa-sync-alt"></i>
</button>
<input className="w-full bg-gray-50 border border-gray-200 text-gray-800 text-sm rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 block p-2.5 transition-all outline-none" id="searchInput" placeholder="Search location..." type="text"/>
<button className="bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg text-sm px-4 py-2 transition-colors" onClick={() => window.searchLocation()}>
<i className="fas fa-search"></i>
</button>
</div>

<div className="grid grid-cols-2 gap-2 mt-4">
<button className="flex items-center justify-center gap-2 bg-green-50 hover:bg-green-100 border border-green-200 text-green-700 rounded-lg py-2 text-sm font-semibold transition-colors shadow-sm" onClick={() => window.startDrawingLand()}>
<i className="fas fa-draw-polygon"></i> Measure Land
                    </button>
<button className="flex items-center justify-center gap-2 bg-blue-50 hover:bg-blue-100 border border-blue-200 text-blue-700 rounded-lg py-2 text-sm font-semibold transition-colors shadow-sm" onClick={() => window.startDrawingRoad()}>
<i className="fas fa-route"></i> Measure Road
                    </button>
</div>
<hr className="border-gray-100"/>

<div className="grid grid-cols-2 gap-4">

<div className="col-span-2 space-y-1">
<label className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1">
<i className="fas fa-draw-polygon text-green-500"></i> Total Land Area
                        </label>
<div className="relative">
<input className="w-full bg-green-50/50 border border-green-200 text-gray-800 text-base font-semibold rounded-lg block p-3 outline-none" id="area" placeholder="Draw a shape..." readOnly type="text"/>
</div>
</div>

<div className="col-span-2 space-y-1">
<label className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1">
<i className="fas fa-th text-green-600"></i> พื้นที่ (ไร่-งาน-ตร.วา)
                        </label>
<div className="relative">
<input className="w-full bg-green-100 border border-green-300 text-gray-800 text-base font-semibold rounded-lg block p-3 outline-none" id="area-thai" placeholder="Draw a shape..." readOnly type="text"/>
</div>
</div>

<div className="col-span-2 space-y-1">
<label className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1">
<i className="fas fa-location-dot text-red-500"></i> พิกัดจุดกึ่งกลางที่ดิน (Center Coordinate)
                        </label>
<div className="grid grid-cols-2 gap-2">
<input className="w-full bg-red-50 border border-red-200 text-gray-800 text-sm font-semibold rounded-lg block p-2.5 outline-none" id="center-lat" placeholder="Latitude" readOnly type="text"/>
<input className="w-full bg-red-50 border border-red-200 text-gray-800 text-sm font-semibold rounded-lg block p-2.5 outline-none" id="center-lng" placeholder="Longitude" readOnly type="text"/>
</div>
<div className="grid grid-cols-3 gap-2 pt-1">
<button className="bg-gray-50 hover:bg-gray-100 border border-gray-200 text-gray-700 rounded-lg py-2 text-xs font-semibold transition-colors" onClick={() => window.copyLat && window.copyLat()}>
<i className="fas fa-copy mr-1"></i> Copy Lat
                            </button>
<button className="bg-gray-50 hover:bg-gray-100 border border-gray-200 text-gray-700 rounded-lg py-2 text-xs font-semibold transition-colors" onClick={() => window.copyLng && window.copyLng()}>
<i className="fas fa-copy mr-1"></i> Copy Long
                            </button>
<button className="bg-purple-600 hover:bg-purple-700 text-white rounded-lg py-2 text-xs font-semibold transition-colors" onClick={() => window.openDptCoordinateSearch && window.openDptCoordinateSearch()}>
<i className="fas fa-search-location mr-1"></i> ตรวจสอบการใช้งาน
                            </button>
</div>
<p className="text-[11px] leading-snug text-gray-400">
                            ปุ่มตรวจสอบการใช้งานจะส่งพิกัดไปตรวจสอบข้อมูลผังเมืองและแสดงผลลัพธ์บนหน้าเว็บ
                        </p>
</div>

<div className="col-span-1 space-y-1 mt-2">
<label className="text-xs font-semibold text-gray-500 uppercase tracking-wider">
                            จำนวนชั้น
                        </label>
<input className="w-full bg-white border border-gray-300 text-gray-800 text-sm rounded-lg focus:ring-2 focus:ring-blue-400 focus:border-blue-400 block p-2.5 outline-none" id="numFloors" type="number" defaultValue="4"/>
</div>
<div className="col-span-1 space-y-1 mt-2">
<label className="text-xs font-semibold text-gray-500 uppercase tracking-wider">
                            ความสูง/ชั้น (ม.)
                        </label>
<input className="w-full bg-white border border-gray-300 text-gray-800 text-sm rounded-lg focus:ring-2 focus:ring-blue-400 focus:border-blue-400 block p-2.5 outline-none" id="floorHeight" step="0.1" type="number" defaultValue="3.5"/>
</div>

<div className="col-span-2 space-y-1">
<label className="text-xs font-semibold text-gray-500 uppercase tracking-wider">
<i className="fas fa-road text-gray-400"></i> Road Frontage Setback (m) <span className="text-[10px] lowercase text-gray-400 font-normal">(Click map label to select)</span>
</label>
<input className="w-full bg-blue-50 border border-blue-200 text-blue-800 text-sm font-semibold rounded-lg block p-2.5 outline-none" id="roadFrontage" placeholder="Select from map..." readOnly type="text"/>
</div>

<div className="col-span-2 space-y-1">
<label className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1">
<i className="fas fa-route text-blue-500"></i> ระยะทาง/ถนน (Ruler)
                        </label>
<input className="w-full bg-gray-50 border border-gray-200 text-gray-800 text-base font-semibold rounded-lg block p-3 outline-none" id="ruler" placeholder="Draw a line..." readOnly type="text"/>
</div>
</div> 
<div className="flex gap-3 pt-2">
<button className="flex-1 bg-red-50 hover:bg-red-100 text-red-600 border border-red-200 font-semibold rounded-lg text-sm px-5 py-2.5 text-center transition-colors" onClick={() => window.clearMap && window.clearMap()}>
<i className="fas fa-trash-alt mr-1"></i> Clear Map
                    </button>
<button className="flex-1 bg-orange-50 hover:bg-orange-100 text-orange-700 border border-orange-200 font-semibold rounded-lg text-sm px-5 py-2.5 text-center transition-colors" onClick={() => window.resetAll && window.resetAll()}>
<i className="fas fa-rotate-left mr-1"></i> Reset
                    </button>
<button className="hidden flex-1 bg-cyan-600 hover:bg-cyan-700 text-white font-semibold rounded-lg text-sm px-5 py-2.5 text-center transition-colors shadow-[0_0_10px_rgba(0,255,255,0.5)]" id="btn-3d" onClick={() => window.show3DModel()}>
<i className="fas fa-cube mr-1"></i> สร้าง 3D บนที่ดิน
                    </button>
</div>
</div>
</div>
</div>


    </main>
  );
}
