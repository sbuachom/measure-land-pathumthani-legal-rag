// UI Panel Toggle Function
        let isPanelMinimized = false;
        function togglePanel() {
            const body = document.getElementById('panel-body');
            const btn = document.getElementById('minimize-btn');
            isPanelMinimized = !isPanelMinimized;
            
            if (isPanelMinimized) {
                body.style.display = 'none';
                btn.style.transform = 'rotate(180deg)';
            } else {
                body.style.display = 'block';
                btn.style.transform = 'rotate(0deg)';
            }
        }

        // Utility for custom notifications (avoids window.alert)
        function showMessage(text) {
            const msgBox = document.getElementById('message-box');
            document.getElementById('message-text').innerText = text;
            msgBox.classList.add('show');
            setTimeout(() => {
                msgBox.classList.remove('show');
            }, 3500);
        }

        // Initialize Map
        // เริ่มจากกรุงเทพฯ เป็น fallback แล้วพยายามย้ายไปตำแหน่งปัจจุบันของผู้ใช้ทันที
        const DEFAULT_CENTER = [13.7563, 100.5018];
        const map = L.map('map', {
            zoomControl: false,
            preferCanvas: true
        }).setView(DEFAULT_CENTER, 16);

        // Add Zoom Control to bottom left to avoid UI overlaps
        L.control.zoom({ position: 'bottomleft' }).addTo(map);

        // Google Maps base layers
        // ค่าเริ่มต้นใช้ Google Hybrid เพื่อให้เห็นทั้งภาพดาวเทียม ถนน และชื่อสถานที่
        // หมายเหตุ: หากใช้งานเชิง production ควรเปลี่ยนไปใช้ Google Maps JavaScript API พร้อม API Key ตามเงื่อนไขของ Google
        const googleHybridLayer = L.tileLayer('https://{s}.google.com/vt/lyrs=y&x={x}&y={y}&z={z}&hl=th&gl=TH', {
            subdomains: ['mt0', 'mt1', 'mt2', 'mt3'],
            attribution: '&copy; Google Maps',
            maxZoom: 21,
            crossOrigin: true
        }).addTo(map);

        const googleSatelliteLayer = L.tileLayer('https://{s}.google.com/vt/lyrs=s&x={x}&y={y}&z={z}&hl=th&gl=TH', {
            subdomains: ['mt0', 'mt1', 'mt2', 'mt3'],
            attribution: '&copy; Google Maps',
            maxZoom: 21,
            crossOrigin: true
        });

        const googleRoadmapLayer = L.tileLayer('https://{s}.google.com/vt/lyrs=m&x={x}&y={y}&z={z}&hl=th&gl=TH', {
            subdomains: ['mt0', 'mt1', 'mt2', 'mt3'],
            attribution: '&copy; Google Maps',
            maxZoom: 21,
            crossOrigin: true
        });

        const googleTerrainLayer = L.tileLayer('https://{s}.google.com/vt/lyrs=p&x={x}&y={y}&z={z}&hl=th&gl=TH', {
            subdomains: ['mt0', 'mt1', 'mt2', 'mt3'],
            attribution: '&copy; Google Maps',
            maxZoom: 21,
            crossOrigin: true
        });

        L.control.layers(
            {
                'Google Hybrid': googleHybridLayer,
                'Google Satellite': googleSatelliteLayer,
                'Google Roadmap': googleRoadmapLayer,
                'Google Terrain': googleTerrainLayer
            },
            {},
            { position: 'bottomright', collapsed: true }
        ).addTo(map);

        // FeatureGroup is to store editable layers
        const drawnItems = new L.FeatureGroup();
        map.addLayer(drawnItems);

        // User-supplied cadastral geometry is a separate map layer, not zoning.
        // Fetch only the viewport at parcel-level zoom; never load all records.
        let parcelEnabled = true, parcelStatusData = null, parcelLayer = null;
        let parcelRequest = null, parcelTimer = null, drawingParcel = false;
        const parcelStatusText = text => {const el=document.getElementById('parcel-layer-status');if(el)el.textContent=text;};
        const clearParcelLayer = () => {if(parcelLayer)map.removeLayer(parcelLayer);parcelLayer=null;};
        function selectableParcel(geometry) {
            const g=geometry?.type==='MultiPolygon'&&geometry.coordinates.length===1?{type:'Polygon',coordinates:geometry.coordinates[0]}:geometry;
            if(g?.type!=='Polygon'||g.coordinates.length!==1||g.coordinates[0].length<4||g.coordinates[0].length>201)return null;
            try{if(turf.kinks(g).features.length)return null;}catch(e){return null;}
            const ring=g.coordinates[0], unique=new Set(ring.slice(0,-1).map(p=>p.join(',')));
            if(unique.size!==ring.length-1)return null;
            return g;
        }
        function chooseParcel(geometry, source) {
            const g=selectableParcel(geometry);
            if(!g){showMessage('รูปแปลงนี้มีหลายส่วน/รูในรูป/จุดจำนวนมาก โปรดวัดด้วยตนเอง');return;}
            drawnItems.clearLayers();resetInputs();map.closePopup();
            const polygon=L.polygon(g.coordinates[0].slice(0,-1).map(([lng,lat])=>[lat,lng]),{color:'#EAB308',weight:3,fillOpacity:0.4});
            map.fire(L.Draw.Event.CREATED,{layer:polygon,layerType:'polygon'});
            showMessage('เลือกแนวเขตจาก '+source+' · พื้นที่โดยประมาณ');
        }
        function bindParcel(feature, layer) {
            layer.on('click',function(e){
                if(drawingParcel)return;
                L.DomEvent.stopPropagation(e);
                const node=document.createElement('div');
                const title=document.createElement('b');title.textContent='ขอบเขตที่ดิน';node.appendChild(title);
                const desc=document.createElement('p');desc.textContent=feature.properties?.source_label||'ข้อมูลที่ผู้ใช้นำเข้า';node.appendChild(desc);
                const area=document.createElement('p');area.textContent=turf.area(feature).toLocaleString('en-US',{maximumFractionDigits:2})+' ตร.ม. (ประมาณ)';node.appendChild(area);
                const btn=document.createElement('button');btn.type='button';btn.textContent='เลือกแปลงนี้';btn.className='bg-blue-900 text-white rounded-md px-3 py-2 font-bold';btn.onclick=()=>chooseParcel(feature.geometry,desc.textContent);node.appendChild(btn);
                const note=document.createElement('p');note.textContent=(feature.properties?.datum_operation ? 'Datum '+feature.properties.datum_operation+' · ' : 'Datum ยังไม่ยืนยัน · ')+'แนวเขตจากไฟล์ผู้ใช้ ไม่ใช่หลักฐานกรรมสิทธิ์หรือผังสี';note.style.fontSize='10px';node.appendChild(note);
                L.popup().setLatLng(e.latlng).setContent(node).openOn(map);
            });
        }
        async function loadParcelViewport() {
            parcelRequest?.abort();clearParcelLayer();
            if(!parcelEnabled||drawingParcel)return;
            if(!parcelStatusData){
                try{const r=await fetch('/api/v1/parcels/status');if(!r.ok)throw Error();parcelStatusData=await r.json();}
                catch(e){parcelStatusText('ยังเชื่อมต่อชั้นข้อมูลขอบเขตไม่ได้');return;}
            }
            if(!parcelEnabled||drawingParcel)return;
            if(!parcelStatusData.ready){parcelStatusText('ยังไม่ได้ติดตั้งไฟล์ขอบเขตที่ดิน');return;}
            if(map.getZoom()<17){parcelStatusText('ซูมระดับ 17 ขึ้นไปเพื่อแสดงขอบเขต');return;}
            const b=map.getBounds(), query=new URLSearchParams({west:b.getWest(),south:b.getSouth(),east:b.getEast(),north:b.getNorth()});
            const req=new AbortController();parcelRequest=req;parcelStatusText('กำลังโหลดแนวเขตบริเวณที่มองเห็น…');
            try{
                const response=await fetch('/api/v1/parcels/viewport?'+query,{signal:req.signal});
                if(!response.ok)throw Error('viewport request');
                const data=await response.json();
                if(req.signal.aborted||req!==parcelRequest||!parcelEnabled||drawingParcel)return;
                parcelLayer=L.geoJSON(data,{style:{color:'#28e2eb',weight:1.3,opacity:0.95,fillColor:'#29c9d6',fillOpacity:0.06},onEachFeature:bindParcel}).addTo(map);
                drawnItems.eachLayer(l=>l.bringToFront?.());
                parcelStatusText(data.truncated?'แสดง '+data.features.length+' ขอบเขต · ซูมเข้าเพื่อดูทั้งหมด':data.zoom_required?'ซูมเข้าเพื่อดูแนวเขต':data.features.length?'แสดง '+data.features.length.toLocaleString()+' ขอบเขต · คลิกเพื่อเลือกแปลง':'ไม่พบแนวเขตบริเวณนี้ในไฟล์ที่นำเข้า');
            }catch(e){if(!req.signal.aborted)parcelStatusText('ยังโหลดแนวเขตไม่ได้ กรุณาลองใหม่');}
        }
        function scheduleParcels(){clearTimeout(parcelTimer);parcelTimer=setTimeout(loadParcelViewport,180);}
        window.toggleParcelBoundaries=enabled=>{parcelEnabled=enabled;parcelRequest?.abort();clearParcelLayer();enabled?scheduleParcels():parcelStatusText('ปิดชั้นขอบเขตที่ดิน');};
        map.on('moveend zoomend',scheduleParcels);
        map.on('draw:drawstart',()=>{drawingParcel=true;parcelRequest?.abort();clearParcelLayer();});
        map.on('draw:drawstop',()=>{drawingParcel=false;scheduleParcels();});
        scheduleParcels();

        // Setup custom vertex icon (circle, smaller)
        const vertexIcon = L.divIcon({
            className: 'custom-vertex-icon',
            iconSize: [10, 10],
            iconAnchor: [5, 5]
        });

        // Setup custom drawing instances (replacing default toolbar)
        const polygonDrawer = new L.Draw.Polygon(map, {
            allowIntersection: false,
            showArea: true,
            icon: vertexIcon,
            touchIcon: vertexIcon,
            shapeOptions: {
                color: '#EAB308', // Yellow for high visibility
                weight: 3,
                fillOpacity: 0.4
            }
        });

        const polylineDrawer = new L.Draw.Polyline(map, {
            icon: vertexIcon,
            touchIcon: vertexIcon,
            shapeOptions: {
                color: '#EAB308', // Yellow
                weight: 4,
                opacity: 0.9
            }
        });

        function startDrawingLand() {
            polylineDrawer.disable();
            polygonDrawer.enable();
            showMessage("Click on the map to start drawing land boundaries. Click the first point to finish.");
        }

        function startDrawingRoad() {
            polygonDrawer.disable();
            polylineDrawer.enable();
            showMessage("Click on the map to start measuring road distance. Click the last point to finish.");
        }

        let selectedFrontageLabel = null;
        let currentPolygonCoords = null; // Parcel geometry for measurements, DPT and Legal RAG
        let centerCoordinateMarker = null; // Marker for polygon center coordinate
        let searchLocationMarker = null; // Marker for searched location
        let currentLocationMarker = null; // Marker for current location

        // Helper function to add distance labels to each side of a shape
        function addEdgeLabels(layer) {
            const latlngs = layer.getLatLngs();
            // Polygon stores coordinates in a nested array, polyline does not
            const points = layer instanceof L.Polygon ? latlngs[0] : latlngs;
            const len = points.length;
            
            // Loop through all points (close the loop if it's a polygon)
            const loopCount = layer instanceof L.Polygon ? len : len - 1;

            for (let i = 0; i < loopCount; i++) {
                const p1 = points[i];
                const p2 = points[(i + 1) % len];
                
                // Calculate distance in meters
                const distance = map.distance(p1, p2); 
                
                // Find midpoint to place the label
                const midLat = (p1.lat + p2.lat) / 2;
                const midLng = (p1.lng + p2.lng) / 2;
                
                const formattedDistance = distance.toLocaleString(undefined, {minimumFractionDigits: 1, maximumFractionDigits: 1});
                const rawDistance = distance.toFixed(2);

                const labelIcon = L.divIcon({
                    className: 'custom-edge-label-wrapper', // removes default leaflet background
                    html: `<div class="edge-label-container" data-distance="${rawDistance}" data-segment-index="${i}" title="Click to set as road frontage">
                               <i class="fas fa-ruler edge-label-icon"></i>
                               <span>${formattedDistance} m</span>
                           </div>`,
                    iconSize: [0, 0] // Centering is handled by CSS transform in html
                });
                
                const marker = L.marker([midLat, midLng], {icon: labelIcon});
                
                // Add click event to select as road frontage
                marker.on('click', function(e) {
                    // Deselect previous
                    if (selectedFrontageLabel) {
                        selectedFrontageLabel.classList.remove('selected-road-frontage');
                    }
                    // Select new
                    const labelDiv = e.target.getElement().querySelector('.edge-label-container');
                    labelDiv.classList.add('selected-road-frontage');
                    selectedFrontageLabel = labelDiv;
                    
                    
                    // Update input
                    document.getElementById('roadFrontage').value = labelDiv.getAttribute('data-distance');
                    showMessage("Road frontage selected.");
                });

                drawnItems.addLayer(marker);
            }
        }



        // Calculate and display the center latitude/longitude of the drawn land polygon
        // หมายเหตุ: ไม่แสดง marker พิกัดบนแผนที่ ตาม requirement ล่าสุด
        let latestCenterLatitude = null;
        let latestCenterLongitude = null;

        function updateCenterCoordinate(layer, geojson) {
            // Turf centroid returns [longitude, latitude]
            const centroid = turf.centroid(geojson);
            const lng = centroid.geometry.coordinates[0];
            const lat = centroid.geometry.coordinates[1];

            latestCenterLatitude = lat;
            latestCenterLongitude = lng;

            document.getElementById('center-lat').value = lat.toFixed(6);
            document.getElementById('center-lng').value = lng.toFixed(6);

            // หากเคยมี marker จากเวอร์ชันเก่า ให้ลบออก และไม่สร้างใหม่
            if (centerCoordinateMarker) {
                drawnItems.removeLayer(centerCoordinateMarker);
                centerCoordinateMarker = null;
            }
        }

        async function copyTextToClipboard(text, successText) {
            try {
                if (navigator.clipboard && window.isSecureContext) {
                await navigator.clipboard.writeText(text);
                showMessage(successText);
                return;
            }

            const textarea = document.createElement('textarea');
            textarea.value = text;
            textarea.style.position = 'fixed';
            textarea.style.left = '-9999px';
            textarea.style.top = '-9999px';

            document.body.appendChild(textarea);
            textarea.focus();
            textarea.select();

            const successful = document.execCommand('copy');
            document.body.removeChild(textarea);

        if (successful) {
            showMessage(successText);
        } else {
            throw new Error('document.execCommand copy failed');
        }
            } catch (err) {
            console.warn('Clipboard error:', err);
            showMessage('คัดลอกไม่สำเร็จ กรุณาคัดลอกจากช่องพิกัดโดยตรง');
            }
        }

        function getCenterCoordinateValues() {
            const lat = document.getElementById('center-lat').value.trim();
            const lng = document.getElementById('center-lng').value.trim();
            if (!lat || !lng) {
                showMessage('กรุณาวาดกรอบที่ดินก่อน เพื่อคำนวณพิกัดกึ่งกลาง');
                return null;
            }
            return { lat, lng };
        }

        function copyLat() {
            const coord = getCenterCoordinateValues();
            if (!coord) return;
            copyTextToClipboard(coord.lat, 'คัดลอก Latitude แล้ว');
        }

        function copyLng() {
            const coord = getCenterCoordinateValues();
            if (!coord) return;
            copyTextToClipboard(coord.lng, 'คัดลอก Longitude แล้ว');
        }

        function escapeHtml(value) {
            return String(value ?? '')
                .replaceAll('&', '&amp;')
                .replaceAll('<', '&lt;')
                .replaceAll('>', '&gt;')
                .replaceAll('"', '&quot;')
                .replaceAll("'", '&#039;');
        }

        function isMeaningfulValue(value) {
            if (value === null || value === undefined) return false;
            const text = String(value).trim();
            if (!text) return false;
            return !['null', 'none', 'undefined', '-', 'nan'].includes(text.toLowerCase());
        }

        function renderKeyValueTable(rows) {
    const sourceRows = Array.isArray(rows) ? rows : [];
    const normalRows = [];

    let stationNearby = '';
    let distanceNearby = '';
    let transitType = '';
    let stationName = '';

    sourceRows.forEach(row => {
        const label = String(row.label || row.name || '').trim();
        const upperLabel = label.toUpperCase();
        const value = String(row.value ?? '').trim();

        if (upperLabel.includes('SUBZONE')) return;

        if (label === 'ระบบขนส่งใกล้เคียง') {
            if (value && value !== '-') transitType = value;
            return;
        }

        if (label === 'สถานีใกล้เคียง') {
            if (value && value !== '-') stationName = value;
            return;
        }

        if (label === 'อยู่ในระยะรถไฟฟ้า' || label === 'อยู่ในระยะ') {
            if (value && value !== '-') distanceNearby = value;
            return;
        }

        if (label === 'ข้อมูลรถไฟฟ้าใกล้เคียง') {
            if (value && value !== '-') stationName = value;
            return;
        }

        normalRows.push({ label, value });
    });

    stationNearby = stationNearby || [transitType, stationName].filter(Boolean).join(' ').trim();

    normalRows.push({
        label: 'สถานีใกล้เคียง',
        value: stationNearby || '-'
    });

    normalRows.push({
        label: 'อยู่ในระยะ',
        value: distanceNearby || '-'
    });

    if (!normalRows.length) {
        return `
            <div class="text-xs text-gray-500 bg-white/70 border border-gray-200 rounded-lg p-3">
                ไม่พบข้อมูล
            </div>
        `;
    }

    return `
        <div class="overflow-hidden rounded-xl border border-gray-200 bg-white">
            <table class="min-w-full text-xs">
                <tbody>
                    ${normalRows.map(row => `
                        <tr class="border-b border-gray-100 last:border-b-0">
                            <td class="px-3 py-2 font-semibold text-slate-600 bg-slate-50 w-44">
                                ${escapeHtml(row.label || row.name || '')}
                            </td>
                            <td class="px-3 py-2 text-slate-800">
                                ${escapeHtml(row.value || '-')}
                            </td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        </div>
    `;
}

        function renderCommandMentTable(items) {
    const rows = (items || [])
        .map(item => {
            const rawId = String(item.id || item.ID || '').toUpperCase();
            const match = rawId.match(/^TYPE(\d+)$/);
            if (!match) return null;

            const typeNumber = Number(match[1]);
            if (typeNumber < 1 || typeNumber > 73) return null;

            const name = item.name || item.Name || `TYPE${typeNumber}`;
            const condition = item.condition || item.Condition || '';
            const status = item.status || (
                !condition
                    ? 'allowed'
                    : String(condition).trim() === 'ไม่อนุญาต'
                        ? 'prohibited'
                        : 'conditional'
            );

            return {
                id: `TYPE${typeNumber}`,
                typeNumber,
                name,
                condition,
                status
            };
        })
        .filter(Boolean)
        .sort((a, b) => a.typeNumber - b.typeNumber);

    if (!rows.length) {
        return `
            <div class="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-lg p-3">
                ไม่พบข้อมูล TYPE1 - TYPE73 จาก getCommandMent
            </div>
        `;
    }

    return `
        <div class="overflow-x-auto rounded-xl border border-gray-200 bg-white max-h-[420px]">
            <table class="min-w-full text-xs">
                <thead class="bg-slate-100 text-slate-700 sticky top-0">
                    <tr>
                        <th class="text-left px-3 py-2 border-b border-gray-200 w-20">ID</th>
                        <th class="text-left px-3 py-2 border-b border-gray-200">ประเภทการใช้ประโยชน์</th>
                        <th class="text-left px-3 py-2 border-b border-gray-200 w-56">ผลการตรวจสอบ</th>
                    </tr>
                </thead>
                <tbody>
                    ${rows.map(row => {
                        let statusHtml = '';

                        if (row.status === 'allowed') {
                            statusHtml = `
                                <span class="inline-flex items-center gap-2 px-2 py-1 rounded-full bg-green-50 text-green-700 font-semibold">
                                    <i class="fas fa-building-circle-check"></i>
                                    อนุญาต
                                </span>
                            `;
                        } else if (row.status === 'prohibited') {
                            statusHtml = `
                                <span class="inline-flex items-center gap-2 px-2 py-1 rounded-full bg-red-50 text-red-700 font-semibold">
                                    <i class="fas fa-xmark"></i>
                                    ไม่อนุญาต
                                </span>
                            `;
                        } else {
                            statusHtml = `
                                <span class="inline-flex items-center gap-2 px-2 py-1 rounded-full bg-amber-50 text-amber-700 font-semibold">
                                    <i class="fas fa-triangle-exclamation"></i>
                                    ${escapeHtml(row.condition)}
                                </span>
                            `;
                        }

                        return `
                            <tr class="hover:bg-slate-50">
                                <td class="px-3 py-2 border-b border-gray-100 font-semibold text-slate-600">
                                    ${escapeHtml(row.id)}
                                </td>
                                <td class="px-3 py-2 border-b border-gray-100 text-slate-800">
                                    ${escapeHtml(row.name)}
                                </td>
                                <td class="px-3 py-2 border-b border-gray-100">
                                    ${statusHtml}
                                </td>
                            </tr>
                        `;
                    }).join('')}
                </tbody>
            </table>
        </div>
    `;
}

        function setPlanningProgress(percent, message) {
            const panel = document.getElementById('planning-progress-panel');
            const bar = document.getElementById('planning-progress-bar');
            const text = document.getElementById('planning-progress-percent');
            const msg = document.getElementById('planning-progress-message');
            const value = Math.max(0, Math.min(100, Number(percent) || 0));
            if (panel) panel.classList.remove('hidden');
            if (bar) bar.style.width = `${value}%`;
            if (text) text.innerText = `${Math.round(value)}%`;
            if (msg) msg.innerText = message || 'กำลังประมวลผล...';
        }

        function hidePlanningProgress(delayMs = 600) {
            const panel = document.getElementById('planning-progress-panel');
            if (!panel) return;
            if (delayMs <= 0) panel.classList.add('hidden');
            else setTimeout(() => panel.classList.add('hidden'), delayMs);
        }

        let latestPlanningResult = null;
        let latestDptJobId = null;
        let legalParcelRevision = 0;
        let activeDptWait = null;
        const DPT_WAIT_LIMIT_MS = 45000;
        function getLegalGeometry() {
            if (!currentPolygonCoords || currentPolygonCoords.length < 3) return null;
            const ring = currentPolygonCoords.map(p => [p.lng, p.lat]);
            if (ring[0][0] !== ring[ring.length - 1][0] || ring[0][1] !== ring[ring.length - 1][1]) ring.push([...ring[0]]);
            return {type: 'Polygon', coordinates: [ring]};
        }
        window.getLandMeasureLegalContext = () => ({ geometry: getLegalGeometry(), dptJobId: latestDptJobId, revision: legalParcelRevision });
        function invalidateLegalParcel() {
            legalParcelRevision++;
            if (activeDptWait) activeDptWait.controller.abort();
            hidePlanningProgress(0);
            latestDptJobId = null;
            resetPlanningResult();
            window.dispatchEvent(new CustomEvent('land-measure-parcel-changed'));
        }

        function plainPlanningText(value) {
            const container = document.createElement('div');
            container.innerHTML = String(value || '').replace(/<br\s*\/?\s*>/gi, '\n');
            return String(container.textContent || '')
                .replace(/\u00a0/g, ' ')
                .replace(/[ \t]+/g, ' ')
                .replace(/\n{3,}/g, '\n\n')
                .trim();
        }

        function summarizePlanningText(value, maxChars) {
            const text = plainPlanningText(value);
            if (!text || text.length <= maxChars) return text || 'ไม่พบข้อมูล';

            const clipped = text.slice(0, maxChars);
            const breakAt = Math.max(clipped.lastIndexOf('\n'), clipped.lastIndexOf(' '));
            const summary = clipped.slice(0, breakAt > maxChars * 0.72 ? breakAt : maxChars).trim();
            return `${summary}\n\n[ข้อความฉบับเต็มมีรายละเอียดเพิ่มเติม กรุณาตรวจสอบจากผลบนหน้าจอหรือเว็บไซต์ DPT]`;
        }

        async function captureLandMapForPdf() {
            if (!currentPolygonCoords || currentPolygonCoords.length < 3) {
                throw new Error('กรุณาวาดขอบเขตแปลงที่ดินก่อนส่งออก PDF');
            }

            const mapElement = document.getElementById('map');
            if (!mapElement) throw new Error('ไม่พบแผนที่สำหรับส่งออก');

            const previousCenter = map.getCenter();
            const previousZoom = map.getZoom();
            const controls = mapElement.querySelector('.leaflet-control-container');
            const previousControlVisibility = controls?.style.visibility || '';

            try {
                const polygonBounds = L.latLngBounds(currentPolygonCoords);
                map.fitBounds(polygonBounds, {
                    padding: [70, 70],
                    maxZoom: 19,
                    animate: false
                });
                map.invalidateSize(false);

                // Give Leaflet enough time to reposition the polygon and load
                // the visible map tiles before html2canvas reads the element.
                await new Promise(resolve => setTimeout(resolve, 1200));
                if (controls) controls.style.visibility = 'hidden';

                const canvas = await window.html2canvas(mapElement, {
                    useCORS: true,
                    allowTaint: false,
                    backgroundColor: '#e2e8f0',
                    logging: false,
                    width: mapElement.clientWidth,
                    height: mapElement.clientHeight,
                    scale: 1.35
                });
                return canvas.toDataURL('image/jpeg', 0.9);
            } finally {
                if (controls) controls.style.visibility = previousControlVisibility;
                map.setView(previousCenter, previousZoom, { animate: false });
                map.invalidateSize(false);
            }
        }

        window.captureLandMapForSummary = captureLandMapForPdf;

        function buildPlanningPdfPages(result, mapImageDataUrl) {
            const dpt = result.dpt || {};
            const root = document.createElement('div');
            root.style.cssText = 'position:fixed;left:-10000px;top:0;width:794px;background:white;font-family:Tahoma,Arial,sans-serif;color:#183453;';
            const page = document.createElement('section');
            page.style.cssText = 'width:794px;height:1123px;box-sizing:border-box;padding:52px;background:white;';
            page.innerHTML = `
                <h1 style="font-size:28px;font-weight:800;border-bottom:4px solid #163659;padding-bottom:20px;">ข้อมูลสีผังเมืองและหมายเลขบริเวณ</h1>
                <p style="font-size:15px;margin:20px 0;">DPT · ผลตรวจพิกัดจุดเดียว</p>
                <div style="padding:22px;background:#edf3f9;border-radius:12px;font-size:22px;line-height:1.8;">
                สีผังเมือง: ${escapeHtml(dpt.zone_color || 'ไม่พบข้อมูล')}<br>
                หมายเลขบริเวณ: ${escapeHtml(dpt.zone_code || 'ไม่พบข้อมูล')}
                </div>
                <p style="font-size:14px;margin:14px 0;">${escapeHtml(dpt.routing?.color_source || '')}</p>
                <img src="${escapeHtml(mapImageDataUrl)}" style="width:100%;height:380px;object-fit:cover;border:1px solid #cbd5e1;">
                <p style="font-size:15px;margin:22px 0;">สีและหมายเลขเป็นข้อมูลระบุบริเวณเท่านั้น ไม่ใช่สิทธิใช้ประโยชน์ที่ดิน ให้ตรวจ PDF ตัวบทและเงื่อนไขใน Legal RAG แยกต่างหาก</p>
                <p style="font-size:12px;color:#64748b;">วันที่ส่งออก: ${escapeHtml(new Date().toLocaleString('th-TH'))} · ไม่ใช่เอกสารรับรองทางราชการ</p>`;
            root.appendChild(page); document.body.appendChild(root);
            return {root,pages:[page]};
        }

        function fitPlanningPdfText(element) {
            if (!element) return;
            let fontSize = 12;
            while (element.scrollHeight > element.clientHeight && fontSize > 8) {
                fontSize -= 0.5;
                element.style.fontSize = `${fontSize}px`;
                element.style.lineHeight = '1.4';
            }
        }

        async function exportPlanningPdf() {
            if (!latestPlanningResult || String(latestPlanningResult.provider || '').toLowerCase() !== 'dpt') {
                showMessage('กรุณาตรวจสอบข้อมูล DPT ก่อนส่งออก PDF');
                return;
            }
            if (!window.html2canvas || !window.jspdf?.jsPDF) {
                showMessage('ยังโหลดเครื่องมือสร้าง PDF ไม่สำเร็จ กรุณาตรวจสอบอินเทอร์เน็ต');
                return;
            }

            const button = document.getElementById('planning-export-pdf-btn');
            if (button) button.disabled = true;
            showMessage('กำลังจับภาพแผนที่และจัดทำ PDF สรุปสีและหมายเลขบริเวณ...');

            let root = null;
            try {
                const mapImageDataUrl = await captureLandMapForPdf();
                const report = buildPlanningPdfPages(latestPlanningResult, mapImageDataUrl);
                root = report.root;
                const pages = report.pages;
                await Promise.all(Array.from(root.querySelectorAll('img')).map(img => {
                    if (img.complete) return Promise.resolve();
                    return new Promise(resolve => {
                        img.onload = resolve;
                        img.onerror = resolve;
                    });
                }));
                root.querySelectorAll('[data-fit-text]').forEach(fitPlanningPdfText);

                const pdf = new window.jspdf.jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4' });
                for (let index = 0; index < pages.length; index++) {
                    const canvas = await window.html2canvas(pages[index], {
                        scale: 2,
                        useCORS: true,
                        backgroundColor: '#ffffff',
                        logging: false
                    });
                    if (index > 0) pdf.addPage('a4', 'portrait');
                    pdf.addImage(canvas.toDataURL('image/jpeg', 0.94), 'JPEG', 0, 0, 210, 297, undefined, 'FAST');
                }

                const planName = String(latestPlanningResult.dpt?.zone_code || 'DPT')
                    .replace(/[\\/:*?"<>|]/g, '-')
                    .replace(/\s+/g, '_');
                pdf.save(`สรุปการใช้ประโยชน์ที่ดิน_${planName}_พร้อมแผนที่.pdf`);
                showMessage('ส่งออก PDF จำนวน 2 หน้าเรียบร้อยแล้ว');
            } catch (error) {
                console.error('PDF export error:', error);
                showMessage(`ส่งออก PDF ไม่สำเร็จ: ${error.message}`);
            } finally {
                if (root) root.remove();
                if (button) button.disabled = false;
            }
        }

        function resetPlanningResult() {
            const panel = document.getElementById('planning-result-panel');
            const content = document.getElementById('planning-result-content');
            const source = document.getElementById('planning-result-source');
            const exportButton = document.getElementById('planning-export-pdf-btn');
            latestPlanningResult = null;
            latestDptJobId = null;
            if (panel) panel.classList.add('hidden');
            if (content) content.innerHTML = '';
            if (source) source.innerText = '';
            if (exportButton) exportButton.classList.add('hidden');
        }

        function renderPlanningResult(result) {
            const panel = document.getElementById('planning-result-panel');
            const source = document.getElementById('planning-result-source');
            const content = document.getElementById('planning-result-content');
            const collapseIcon = document.getElementById('planning-result-collapse-icon');
            if (!panel || !content) return;

            const provider = String(result.provider || result.source || '').toLowerCase();
            const isBma = provider === 'bma' || provider === 'bangkok city plan gis';
            const isDpt = provider === 'dpt';
            const exportButton = document.getElementById('planning-export-pdf-btn');
            latestPlanningResult = result;

            if (source) source.innerText = isBma ? 'Bangkok City Plan GIS — ผังสี' : result.dpt?.routing?.source_transport==='client_browser' ? 'DPT ผ่าน Chrome ผู้ใช้ · ไม่ยืนยันฝั่งเซิร์ฟเวอร์' : 'DPT';
            if (exportButton) exportButton.classList.toggle('hidden', !(isDpt && result.found && result.dpt?.zone_color && result.dpt?.zone_code && !result.dpt?.routing?.legend_conflict));
            content.classList.remove('hidden');
            if (collapseIcon) {
                collapseIcon.classList.remove('fa-chevron-up');
                collapseIcon.classList.add('fa-chevron-down');
            }

            if (isBma) {
                let landuseRows = [];
                if (Array.isArray(result.landuse)) {
                    landuseRows = result.landuse.map(item => ({
                        label: item.name || item.label || '',
                        value: item.value || ''
                    }));
                } else if (result.landuse && typeof result.landuse === 'object') {
                    landuseRows = Object.entries(result.landuse).map(([label, value]) => ({ label, value }));
                } else if (result.landuse_object && typeof result.landuse_object === 'object') {
                    landuseRows = Object.entries(result.landuse_object).map(([label, value]) => ({ label, value }));
                }
                content.innerHTML = `
                    <div>
                        <div class="rounded-2xl border border-purple-200 bg-gradient-to-br from-purple-50 to-white p-4 shadow-sm">
                            <div class="flex items-center justify-between gap-3 mb-3">
                                <h4 class="font-extrabold text-purple-900 text-base flex items-center gap-2">
                                    <i class="fas fa-layer-group text-purple-600"></i>
                                    ผังสีกรุงเทพมหานคร
                                </h4>
                                ${result.zone ? `
                                    <span class="shrink-0 rounded-full bg-purple-100 px-3 py-1 text-xs font-extrabold text-purple-800 border border-purple-200">
                                        Zone: ${escapeHtml(result.zone)}
                                    </span>
                                ` : ''}
                            </div>
                            <p class="text-xs text-purple-700 mb-3">
                                แสดงเฉพาะประเภทการใช้ประโยชน์ รหัส Zone และสีผังเมือง
                            </p>
                            ${renderKeyValueTable(landuseRows)}
                        </div>
                    </div>
                `;
            } else if (isDpt) {
                const dpt = result.dpt || {};
                const route = dpt.routing || {};
                const complete = Boolean(result.found && dpt.zone_color && dpt.zone_code && !route.legend_conflict);
                const queryPoint = result.request_coordinate;
                content.innerHTML = `
                    <div class="space-y-3">
                        <div class="rounded-2xl border border-blue-200 bg-blue-50 p-4">
                            <div class="text-xs font-bold text-slate-600">สีผังเมือง</div>
                            <div class="flex items-center gap-3 mt-1">
                                ${typeof dpt.landuse_image_data_url==='string'&&/^data:image\/png;base64,[A-Za-z0-9+/=]+$/.test(dpt.landuse_image_data_url)?'<img src="'+escapeHtml(dpt.landuse_image_data_url)+'" class="w-12 h-12 object-contain border border-white rounded-md" alt="สัญลักษณ์ผังสีจาก DPT">':''}
                                <div class="text-xl font-extrabold text-slate-800">${escapeHtml(dpt.zone_color || 'ยังไม่ยืนยันชื่อสี')}</div>
                            </div>
                            <div class="text-xs font-bold text-slate-600 mt-3">หมายเลขบริเวณ</div>
                            <div class="text-xl font-extrabold text-slate-800">${escapeHtml(dpt.zone_code || 'ไม่พบข้อมูล')}</div>
                            <p class="text-xs text-slate-600 mt-2">${route.plan_name ? escapeHtml(route.plan_name) : 'ยังไม่พบชื่อผังเมือง'}</p>
                            <p class="text-xs text-slate-600 mt-2">${route.color_source?.startsWith('DPT usecode symbol')?'สีอ่านจากสัญลักษณ์ผังสีจริงของ DPT · พิกัดจุดเดียว':route.color_source?.includes('PDF')?'สีอ้างอิงจากบัญชีสี PDF ของผังที่ตรงกัน (ยังต้องยืนยันฉบับปัจจุบัน)':'ข้อมูลพิกัดจุดเดียว'}</p>
                            ${queryPoint ? '<p class="text-xs text-slate-600">พิกัดที่ส่งตรวจ: '+escapeHtml(queryPoint.lat)+', '+escapeHtml(queryPoint.lng)+' · ไม่ใช่ผลทั้งแปลง</p>' : ''}
                            ${route.color_evidence_pdf ? '<a class="text-xs underline text-blue-800" href="'+(route.color_evidence_pdf==='/api/v1/legal/pdf/PT_TKL_AMEND_2568#page=1'?'/api/v1/legal/pdf/PT_TKL_AMEND_2568#page=1':'/api/v1/legal/pdf/PT_TKL_AMEND_2565#page=3')+'" target="_blank" rel="noopener noreferrer">เปิดแผนที่และบัญชีสี PDF</a>' : ''}
                            ${!complete ? '<p class="text-sm text-amber-800 mt-2">'+escapeHtml(result.message || 'ข้อมูลสีหรือหมายเลขไม่ครบ ต้องตรวจสอบ DPT อีกครั้ง')+'</p><a class="text-xs underline text-blue-800" href="https://landuseplan.dpt.go.th/map/" target="_blank" rel="noopener noreferrer">ตรวจสอบเว็บไซต์ DPT</a><p class="text-xs mt-1"><a class="underline text-blue-800" href="https://github.com/sbuachom/measure-land-pathumthani-legal-rag/tree/main/browser_connector" target="_blank" rel="noopener noreferrer">วิธีติดตั้ง Chrome DPT Connector</a></p><p class="text-xs mt-1">หากตรวจสีด้วยตนเองแล้ว ให้เปิด Legal RAG และเลือกแท็บ กรอกผังเอง</p>' : ''}
                        </div>
                        <button class="w-full bg-blue-900 text-white p-3 rounded-lg font-bold" id="planning-legal-rag-btn" ${complete?'':'disabled style="opacity:0.5;cursor:not-allowed"'}>${complete?'ตรวจ PDF กฎหมาย':'รอข้อมูลสีและหมายเลขครบ'}</button>
                        ${complete?'':'<button class="w-full border border-blue-300 rounded-lg p-3 font-semibold" id="planning-preliminary-report-btn">ดูรายงานข้อมูลแปลงเบื้องต้น (ยังไม่ได้ยืนยันผัง)</button><button class="w-full border border-slate-300 rounded-lg p-3 font-semibold" id="planning-manual-rag-btn">กรอกสีและหมายเลขจาก DPT เอง</button>'}
                    </div>`;
                document.getElementById('planning-legal-rag-btn')?.addEventListener('click',()=>window.dispatchEvent(new CustomEvent('land-measure-legal-ready')));
                document.getElementById('planning-preliminary-report-btn')?.addEventListener('click',()=>{panel.classList.add('hidden');window.dispatchEvent(new CustomEvent('land-measure-legal-ready'));});
                document.getElementById('planning-manual-rag-btn')?.addEventListener('click',()=>{panel.classList.add('hidden');window.dispatchEvent(new CustomEvent('land-measure-legal-manual'));});
            } else {
                content.innerHTML = `<p class="text-xs text-gray-600">${escapeHtml(result.message || 'ไม่พบข้อมูลผลลัพธ์')}</p>`;
            }
            panel.classList.remove('hidden');
        }

        function renderPlanningFailure(message) {
            resetPlanningResult();
            const panel = document.getElementById('planning-result-panel');
            const content = document.getElementById('planning-result-content');
            const source = document.getElementById('planning-result-source');
            const collapseIcon = document.getElementById('planning-result-collapse-icon');
            if (!panel || !content) return;
            if (source) source.textContent = 'DPT · ยังไม่ได้รับผล';
            content.classList.remove('hidden');
            if (collapseIcon) {
                collapseIcon.classList.remove('fa-chevron-up');
                collapseIcon.classList.add('fa-chevron-down');
            }
            content.innerHTML = `
                <div class="space-y-3">
                    <div class="rounded-2xl border border-amber-200 bg-amber-50 p-4">
                        <p class="font-bold text-amber-900">ยังตรวจสอบสีและหมายเลขผังเมืองไม่ได้</p>
                        <p class="mt-2 text-sm text-amber-900">${escapeHtml(message)}</p>
                        <p class="mt-2 text-xs text-slate-700">ขอบเขตและพื้นที่ที่วัดไว้ยังอยู่ครบ ระบบไม่เดาสีหรือหมายเลขผังเมือง</p>
                    </div>
                    <a class="block text-sm font-semibold text-blue-800 underline" href="https://landuseplan.dpt.go.th/map/" target="_blank" rel="noopener noreferrer">เปิดแผนที่ DPT เพื่อตรวจสีและหมายเลขจริง</a>
                    <a class="block text-xs font-semibold text-blue-800 underline" href="https://github.com/sbuachom/measure-land-pathumthani-legal-rag/tree/main/browser_connector" target="_blank" rel="noopener noreferrer">ติดตั้ง Chrome DPT Connector (ตรวจอัตโนมัติจากเครื่องคุณ)</a>
                    <button type="button" id="planning-manual-rag-btn" class="w-full rounded-lg bg-blue-900 p-3 font-bold text-white">กรอกผังเอง → Legal RAG</button>
                    <button type="button" id="planning-preliminary-report-btn" class="w-full rounded-lg border border-blue-300 p-3 font-semibold">ดูรายงานข้อมูลแปลงเบื้องต้น (ยังไม่ได้ยืนยันผัง)</button>
                </div>`;
            document.getElementById('planning-manual-rag-btn')?.addEventListener('click', () => {
                panel.classList.add('hidden');
                window.dispatchEvent(new CustomEvent('land-measure-legal-manual'));
            });
            document.getElementById('planning-preliminary-report-btn')?.addEventListener('click',()=>{panel.classList.add('hidden');window.dispatchEvent(new CustomEvent('land-measure-legal-ready'));});
            panel.classList.remove('hidden');
        }

        function dptSafeErrorMessage(error, wait) {
            if (wait.timedOut) return 'รอผล DPT เกิน 45 วินาที ระบบหยุดรอเพื่อให้ใช้งานต่อได้';
            if (wait.stopped) return 'หยุดรอผล DPT แล้ว สามารถตรวจผังด้วยตนเองได้';
            const detail = String(error?.message || '');
            if (/SessionNotCreated|WebDriver|ChromeDriver|Chromium|Chrome instance|Selenium/i.test(detail))
                return 'เบราว์เซอร์ของระบบตรวจ DPT อัตโนมัติไม่สามารถเริ่มหรือทำงานต่อได้ กรุณาตรวจผังจากเว็บไซต์ DPT แล้วกรอกข้อมูลเอง';
            return 'ยังรับผลจาก DPT ไม่ได้ กรุณาลองใหม่หรือตรวจผังจากเว็บไซต์ DPT แล้วกรอกข้อมูลเอง';
        }

        async function pollPlanningJob(jobId, signal, onProgress = setPlanningProgress) {
            while (!signal.aborted) {
                const response = await fetch(`/job-status/${encodeURIComponent(jobId)}`, {signal});
                if (!response.ok) throw new Error('DPT status request failed');
                const status = await response.json();
                if (status.status === 'error' || status.error || status.success === false) {
                    throw new Error(status.error || status.message || 'DPT failed');
                }
                if (status.status === 'done' || status.done === true) {
                    if (!status.result && !status.data) throw new Error('DPT result missing');
                    return status.result || status.data;
                }
                onProgress(Math.min(99, status.progress ?? status.percent ?? 0), status.message || 'กำลังประมวลผล...');
                await new Promise(resolve => {
                    const finish = () => {clearTimeout(delay);signal.removeEventListener('abort',finish);resolve();};
                    const delay = setTimeout(finish,750);
                    if (signal.aborted) finish(); else signal.addEventListener('abort',finish,{once:true});
                });
            }
            throw new Error('DPT wait stopped');
        }

        function stopDptWait() {
            if (!activeDptWait) return;
            activeDptWait.stopped = true;
            activeDptWait.controller.abort();
        }

        const DPT_CONNECTOR_ID = 'fnaajjlahklehfjipjdlgciopkakcjbd';
        function connectorMessage(message, signal, maxMs) {
            const runtime = window.chrome?.runtime;
            if (!runtime?.sendMessage) return Promise.resolve(null);
            return new Promise((resolve,reject) => {
                let done=false;
                const finish=(err,value)=>{if(done)return;done=true;clearTimeout(timer);signal.removeEventListener('abort',abort);err?reject(err):resolve(value);};
                const abort=()=>finish(new Error('DPT wait stopped'));
                const timer=setTimeout(()=>finish(new Error('Chrome Connector timeout')),maxMs);
                if(signal.aborted){abort();return;}
                signal.addEventListener('abort',abort,{once:true});
                try {runtime.sendMessage(DPT_CONNECTOR_ID,message,response=>{
                    if(runtime.lastError)finish(new Error('Chrome Connector unavailable'));
                    else finish(null,response);
                });} catch(err){finish(err);}
            });
        }

        async function openDptCoordinateSearch({inline = false, signal: externalSignal, onProgress = () => {}} = {}) {
            if (activeDptWait) {if (inline) throw new Error("กำลังตรวจ DPT อยู่ กรุณารอสักครู่"); return;}
            const coord = getCenterCoordinateValues();
            if (!coord) {if (inline) throw new Error("ไม่พบพิกัดแปลง"); return;}
            const revision = legalParcelRevision;
            const geometry = getLegalGeometry();
            const wait = {controller: new AbortController(), timedOut: false, stopped: false};
            const signal = wait.controller.signal;
            const stopInline = () => {wait.stopped = true; wait.controller.abort();};
            if (externalSignal?.aborted) stopInline();
            else externalSignal?.addEventListener('abort', stopInline, {once:true});
            activeDptWait = wait;
            const button = document.getElementById('dpt-check-btn');
            if (button) button.disabled = true;
            const timer = setTimeout(() => {wait.timedOut = true; wait.controller.abort();}, DPT_WAIT_LIMIT_MS);
            try {
                resetPlanningResult();
                if (!inline) window.dispatchEvent(new CustomEvent('land-measure-parcel-changed'));
                const progress = inline ? onProgress : setPlanningProgress;
                progress(5, 'กำลังส่งพิกัดไปตรวจสอบ DPT...');
                const connector = window.chrome?.runtime?.sendMessage ? await connectorMessage({type:'PING_DPT_CONNECTOR'},signal,600).catch(()=>null) : null;
                if(signal.aborted) throw new Error('DPT wait stopped');
                const client = connector?.ok===true;
                const response = await fetch('/open-dpt', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({lat: coord.lat, lng: coord.lng, geometry,...(client?{transport:'client_browser'}:{})}),
                    signal
                });
                const started = await response.json();
                if (!response.ok || !started.success) throw new Error(started.error || started.message || 'DPT request failed');
                let result;
                if(client){
                    if(!started.job_id||!started.client_token||!started.lookup_point)throw new Error('Chrome Connector job unavailable');
                    progress(20,'กำลังตรวจพิกัดใน Chrome ของคุณ...');
                    const observation = await connectorMessage({type:'DPT_LOOKUP',lat:started.lookup_point.lat,lng:started.lookup_point.lng},signal,39000);
                    if(!observation)throw new Error('Chrome Connector did not return a result');
                    progress(85,'กำลังตรวจรูปแบบสีและหมายเลขจาก DPT...');
                    const completion=await fetch('/api/v1/dpt-browser/complete/'+encodeURIComponent(started.job_id),{
                        method:'POST',headers:{'Content-Type':'application/json'},signal,
                        body:JSON.stringify({token:started.client_token,result:observation})
                    });
                    result=await completion.json();
                    if(!completion.ok)throw new Error('Chrome Connector result rejected');
                }else result = started.job_id ? await pollPlanningJob(started.job_id, signal, progress) : started;
                if (revision !== legalParcelRevision) return;
                if (signal.aborted) throw new Error('DPT wait stopped');
                if (!result || result.success === false) throw new Error('DPT result failed');
                latestDptJobId = result.provider === 'dpt' && result.found && result.dpt?.zone_code && result.dpt?.zone_color && !result.dpt?.routing?.legend_conflict ? (started.job_id || null) : null;
                result.request_coordinate = started.lookup_point || {lat: coord.lat, lng: coord.lng};
                if (inline) return {result, jobId:latestDptJobId};
                window.dispatchEvent(new CustomEvent('land-measure-parcel-changed'));
                renderPlanningResult(result);
                if (latestDptJobId) window.dispatchEvent(new CustomEvent('land-measure-legal-ready'));
                showMessage(String(result.provider || result.source || '').toLowerCase() === 'bma' ? 'แสดงข้อมูลผังเมือง กทม. แล้ว' : latestDptJobId ? 'ตรวจสอบสีและหมายเลขแล้ว → Legal RAG' : 'ยังยืนยันสีและหมายเลขผังไม่ได้');
            } catch (error) {
                if (revision !== legalParcelRevision) return;
                console.warn('DPT request did not complete:', error);
                if (inline) throw new Error(dptSafeErrorMessage(error, wait));
                renderPlanningFailure(dptSafeErrorMessage(error, wait));
                showMessage('ยังยืนยันผล DPT ไม่ได้ · ใช้กรอกผังเองได้');
            } finally {
                clearTimeout(timer);
                externalSignal?.removeEventListener('abort', stopInline);
                hidePlanningProgress(0);
                activeDptWait = null;
                if (button) button.disabled = false;
            }
        }

        // Event listener for when drawing is complete
        map.on(L.Draw.Event.CREATED, function (event) {
            const layer = event.layer;
            const type = event.layerType;

            // Convert to GeoJSON for Turf.js calculations
            const geojson = layer.toGeoJSON();

            if (type === 'polygon') {
                // Add shape to map
                drawnItems.addLayer(layer);
                
                currentPolygonCoords = layer.getLatLngs()[0];
                invalidateLegalParcel();
                
                // Add distance labels to each side
                addEdgeLabels(layer);

                // Calculate Area
                const areaSqMeters = turf.area(geojson);
                document.getElementById('area').value = areaSqMeters.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' sq m';
                
                // Calculate Thai Units (Rai - Ngan - Sq. Wa)
                const rai = Math.floor(areaSqMeters / 1600);
                const ngan = Math.floor((areaSqMeters % 1600) / 400);
                const sqWa = ((areaSqMeters % 400) / 4);
                
                document.getElementById('area-thai').value = `${rai} ไร่ ${ngan} งาน ${parseFloat(sqWa.toFixed(2))} ตร.วา`;

                // Calculate center coordinate from the drawn polygon
                updateCenterCoordinate(layer, geojson);
                
                showMessage("คำนวณพื้นที่และพิกัดกึ่งกลางแล้ว สามารถกดปุ่มตรวจสอบการใช้งานเพื่อค้นหาข้อมูลผังเมืองได้");
            }

            if (type === 'polyline') {
                // Calculate total length of the path
                const distanceMeters = turf.length(geojson, {units: 'meters'});
                document.getElementById('ruler').value = distanceMeters.toFixed(2);
                
                // We DO NOT add drawnItems.addLayer(layer) here so the line disappears after measuring
                showMessage("Route distance calculated.");
            }
        });

        // Event listener for edits/deletions to reset inputs if they delete shapes
        map.on(L.Draw.Event.DELETED, function() {
            if(drawnItems.getLayers().length === 0) {
                resetInputs();
            }
        });

        
        // Function to clear map and inputs
        function clearMap() {
            drawnItems.clearLayers();
            resetInputs();
            currentPolygonCoords = null;
            if (searchLocationMarker) {
                map.removeLayer(searchLocationMarker);
                searchLocationMarker = null;
            }
            showMessage("Map cleared.");
        }

        // Helper to clear input fields
        function resetInputs() {
            currentPolygonCoords = null;
            invalidateLegalParcel();
            document.getElementById('area').value = '';
            document.getElementById('area-thai').value = '';
            document.getElementById('center-lat').value = '';
            document.getElementById('center-lng').value = '';
            document.getElementById('roadFrontage').value = '';
            document.getElementById('ruler').value = '';
            selectedFrontageLabel = null;
            centerCoordinateMarker = null;
            latestCenterLatitude = null;
            latestCenterLongitude = null;
        }



        function resetAll() {
            drawnItems.clearLayers();

            if (searchLocationMarker) {
                map.removeLayer(searchLocationMarker);
                searchLocationMarker = null;
            }

            if (currentLocationMarker) {
                map.removeLayer(currentLocationMarker);
                currentLocationMarker = null;
            }

            resetInputs();
            resetPlanningResult();
            hidePlanningProgress(0);

            const searchInput = document.getElementById('searchInput');
            if (searchInput) searchInput.value = '';


            currentPolygonCoords = null;
            selectedFrontageLabel = null;
            latestCenterLatitude = null;
            latestCenterLongitude = null;

            showMessage('Reset ข้อมูลทั้งหมดแล้ว');
        }

        // Get Current Location
        function getCurrentLocation(isAuto = false) {
            if (!navigator.geolocation) {
                if (!isAuto) showMessage("Browser นี้ไม่รองรับ Geolocation");
                return;
            }

            if (!window.isSecureContext && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1') {
                showMessage("Location ใช้งานได้บน HTTPS หรือ localhost เท่านั้น");
                return;
            }

            if (!isAuto) showMessage("กำลังค้นหาตำแหน่งปัจจุบัน...");

            navigator.geolocation.getCurrentPosition(
                (position) => {
                    if (isAuto && explicitMapNavigation) return;
                    const lat = position.coords.latitude;
                    const lng = position.coords.longitude;
                    const accuracy = Math.round(position.coords.accuracy || 0);

                    map.flyTo([lat, lng], 19, { animate: true, duration: 1.5 });

                    if (currentLocationMarker) {
                        map.removeLayer(currentLocationMarker);
                    }

                    currentLocationMarker = L.marker([lat, lng])
                        .addTo(map)
                        .bindPopup(`
                            <div style="font-size:12px">
                                <b>ตำแหน่งปัจจุบัน</b><br/>
                                Lat: ${lat.toFixed(6)}<br/>
                                Lng: ${lng.toFixed(6)}<br/>
                                Accuracy: ~${accuracy} m
                            </div>
                        `)
                        .openPopup();

                    if (!isAuto) {
                        showMessage(`ย้ายไปตำแหน่งปัจจุบันแล้ว${accuracy ? ` (ความแม่นยำ ~${accuracy} ม.)` : ''}`);
                    }
                },
                (error) => {
                    console.error("Geolocation error:", error);
                    let message = "ไม่สามารถดึงตำแหน่งปัจจุบันได้";
                    if (error.code === error.PERMISSION_DENIED) {
                        message = "กรุณาอนุญาต Location ใน Browser ก่อนใช้งาน";
                    } else if (error.code === error.POSITION_UNAVAILABLE) {
                        message = "ไม่พบข้อมูลตำแหน่งจากอุปกรณ์";
                    } else if (error.code === error.TIMEOUT) {
                        message = "หมดเวลาค้นหาตำแหน่ง กรุณาลองใหม่";
                    }
                    if (!isAuto) showMessage(message);
                },
                {
                    enableHighAccuracy: true,
                    timeout: 15000,
                    maximumAge: 0
                }
            );
        }

        // Reload visible map tiles from the online provider. ใช้เมื่ออยากให้ tile ที่แสดงอยู่สดที่สุดตาม provider
        function refreshCurrentMapTiles() {
            Object.values(map._layers).forEach(layer => {
                if (layer instanceof L.TileLayer && typeof layer.redraw === 'function') {
                    layer.redraw();
                }
            });
            showMessage("รีเฟรชแผนที่ปัจจุบันแล้ว");
        }

        // Coordinate searches are WGS84 latitude, longitude, not address geocoding.
        // A numeric pair must never be sent to an address search service.
        let searchSequence = 0;
        let explicitMapNavigation = false;
        function parseCoordinateQuery(query) {
            const number = '[+-]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)';
            const match = query.match(new RegExp('^\\s*(' + number + ')\\s*(?:,|;|\\s+)\\s*(' + number + ')\\s*$'));
            if (!match) return null;
            const lat = Number(match[1]), lon = Number(match[2]);
            return Math.abs(lat) <= 90 && Math.abs(lon) <= 180 ? {lat, lon} : {invalid: true};
        }

        function showSearchLocation(lat, lon, shortName, displayName, direct = false) {
            if (searchLocationMarker) map.removeLayer(searchLocationMarker);
            // The marker itself uses the exact numeric pair, including all input precision.
            // Do not allow the popup to pan the map away from the requested coordinates.
            map.setView([lat, lon], direct ? 19 : 17, {animate: false});
            searchLocationMarker = L.marker([lat, lon], {title: shortName}).addTo(map);
            searchLocationMarker.bindPopup(`
                <div style="min-width:180px">
                    <strong>${escapeHtml(shortName)}</strong><br>
                    <span style="font-size:12px;color:#666;">${escapeHtml(displayName)}</span><br>
                    <span style="font-size:12px;color:#2563eb;">Lat: ${lat.toFixed(6)}, Lng: ${lon.toFixed(6)}</span>
                </div>`, {autoPan: false}).openPopup();
            showMessage(direct ? 'ปักหมุดตรงพิกัด WGS84 ที่กรอกแล้ว' : `Found: ${shortName}`);
        }

        async function searchLocation() {
            const query = document.getElementById('searchInput').value.trim();
            if (!query) {
                showMessage("กรอกชื่อสถานที่ หรือพิกัด Latitude, Longitude");
                return;
            }
            explicitMapNavigation = true;
            const sequence = ++searchSequence;
            const coordinates = parseCoordinateQuery(query);
            if (coordinates) {
                if (coordinates.invalid) {
                    showMessage('พิกัดไม่ถูกต้อง: กรอก Latitude (-90 ถึง 90), Longitude (-180 ถึง 180)');
                    return;
                }
                showSearchLocation(coordinates.lat, coordinates.lon, 'พิกัดที่ค้นหา', 'WGS84 · พิกัดที่กรอกโดยตรง (ไม่ผ่านการค้นหาชื่อสถานที่)', true);
                return;
            }
            showMessage("Searching...");
            try {
                const response = await fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(query)}&limit=1`);
                if (!response.ok) throw new Error('Geocoding request failed');
                const data = await response.json();
                if (sequence !== searchSequence) return;
                if (data && data.length > 0) {
                    const lat = Number(data[0].lat), lon = Number(data[0].lon);
                    if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat)>90 || Math.abs(lon)>180) throw new Error('Invalid geocoding result');
                    const displayName = data[0].display_name || query;
                    showSearchLocation(lat, lon, displayName.split(',')[0], displayName);
                } else {
                    showMessage("Location not found. Try a different term.");
                }
            } catch (error) {
                if (sequence !== searchSequence) return;
                console.error("Search error:", error);
                showMessage("Error searching location. Check your internet connection.");
            }
        }

        // Add Enter key listener for the search bar
        document.getElementById('searchInput').addEventListener('keypress', function (e) {
            if (e.key === 'Enter') {
                searchLocation();
            }
        });

        // Initial welcome message + auto move to current user location if browser allows it
        setTimeout(() => {
            showMessage("พร้อมใช้งาน: ใช้แผนที่ดาวเทียมปัจจุบัน และสามารถกดปุ่มตำแหน่งเพื่อย้ายไปที่ดินจริงได้");
            getCurrentLocation(true);
        }, 1000);

        function togglePlanningResultPanel() {
            const content = document.getElementById('planning-result-content');
            const icon = document.getElementById('planning-result-collapse-icon');
            if (!content) return;
            const isHidden = content.classList.toggle('hidden');
            if (icon) {
                icon.classList.toggle('fa-chevron-down', !isHidden);
                icon.classList.toggle('fa-chevron-up', isHidden);
            }
        }

        window.copyLat = copyLat;
        window.copyLng = copyLng;
        window.openDptCoordinateSearch = openDptCoordinateSearch;
        window.stopDptWait = stopDptWait;
        window.getCurrentLocation = getCurrentLocation;
        window.resetAll = resetAll;
        window.togglePlanningResultPanel = togglePlanningResultPanel;
        window.exportPlanningPdf = exportPlanningPdf;
        window.clearMap = clearMap;
        window.startDrawingLand = startDrawingLand;
        window.startDrawingRoad = startDrawingRoad;
        window.refreshCurrentMapTiles = refreshCurrentMapTiles;
        window.searchLocation = searchLocation;
        window.togglePanel = togglePanel;
