import React from 'react';
import { createRoot } from 'react-dom/client';
import html2canvas from 'html2canvas';
import { jsPDF } from 'jspdf';
import L from 'leaflet';
import * as turf from '@turf/turf';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import 'leaflet/dist/leaflet.css';
import 'leaflet-draw/dist/leaflet.draw.css';
import '@fortawesome/fontawesome-free/css/all.min.css';
import './tailwind.css';
import App from './App.jsx';

window.html2canvas = html2canvas;
window.jspdf = { jsPDF };
window.L = L;
window.turf = turf;
window.THREE = { ...THREE, OrbitControls };

// The legacy drawing core consumes globals. Load Leaflet Draw after global L
// exists; then mount React so the core begins with all dependencies ready.
import('leaflet-draw').then(()=>{
  // Leaflet Draw 1.0.4 readableArea assigns to an undeclared variable in
  // its legacy non-module build; use the same unit conversion in strict ESM.
  L.GeometryUtil.readableArea = (area,isMetric,precision={}) => {
    const digits={km:2,ha:2,m:0,mi:2,ac:2,yd:0,...precision};
    const f=(value,unit)=>L.GeometryUtil.formattedNumber(value,digits[unit]);
    if(isMetric){
      const units=typeof isMetric==='string'?[isMetric]:Array.isArray(isMetric)?isMetric:['ha','m'];
      if(area>=1000000&&units.includes('km'))return f(area*0.000001,'km')+' km²';
      if(area>=10000&&units.includes('ha'))return f(area*0.0001,'ha')+' ha';
      return f(area,'m')+' m²';
    }
    area/=0.836127;
    if(area>=3097600)return f(area/3097600,'mi')+' mi²';
    if(area>=4840)return f(area/4840,'ac')+' acres';
    return f(area,'yd')+' yd²';
  };
  createRoot(document.getElementById('root')).render(
    <React.StrictMode><App /></React.StrictMode>
  );
}).catch(error=>{
  const root=document.getElementById('root');
  root.textContent='ไม่สามารถเริ่มเครื่องมือแผนที่ได้: '+error.message;
});
