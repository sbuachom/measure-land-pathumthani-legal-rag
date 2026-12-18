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

        function minimizeLandMeasurePanel() {
            const body = document.getElementById('panel-body');
            const btn = document.getElementById('minimize-btn');
            isPanelMinimized = true;
            body.style.display = 'none';
            btn.style.transform = 'rotate(180deg)';
        }

        function restoreLandMeasurePanel() {
            const body = document.getElementById('panel-body');
            const btn = document.getElementById('minimize-btn');
            isPanelMinimized = false;
            body.style.display = 'block';
            btn.style.transform = 'rotate(0deg)';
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
        let selectedSegmentIndex = null; // Track which side was selected
        let currentPolygonCoords = null; // Store coords for 3D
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
                    
                    // Save the segment index so the 3D model knows which side is the front
                    selectedSegmentIndex = parseInt(labelDiv.getAttribute('data-segment-index'));
                    
                    // Update input
                    document.getElementById('roadFrontage').value = labelDiv.getAttribute('data-distance');
                    showMessage("Road frontage selected! The 3D building will face this direction.");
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
            setTimeout(() => panel.classList.add('hidden'), delayMs);
        }

        let latestPlanningResult = null;
        let latestDptJobId = null;
        let legalParcelRevision = 0;
        function getLegalGeometry() {
            if (!currentPolygonCoords || currentPolygonCoords.length < 3) return null;
            const ring = currentPolygonCoords.map(p => [p.lng, p.lat]);
            if (ring[0][0] !== ring[ring.length - 1][0] || ring[0][1] !== ring[ring.length - 1][1]) ring.push([...ring[0]]);
            return {type: 'Polygon', coordinates: [ring]};
        }
        window.getLandMeasureLegalContext = () => ({ geometry: getLegalGeometry(), dptJobId: latestDptJobId, revision: legalParcelRevision });
        function invalidateLegalParcel() {
            legalParcelRevision++;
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

            if (source) source.innerText = isBma ? 'Bangkok City Plan GIS — ผังสี' : 'DPT';
            if (exportButton) exportButton.classList.toggle('hidden', !isDpt);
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
                content.innerHTML = `
                    <div class="space-y-3">
                        <div class="rounded-2xl border border-blue-200 bg-blue-50 p-4">
                            <div class="text-xs font-bold text-slate-600">สีผังเมือง</div>
                            <div class="text-xl font-extrabold text-slate-800">${escapeHtml(dpt.zone_color || 'ไม่พบข้อมูล')}</div>
                            <div class="text-xs font-bold text-slate-600 mt-3">หมายเลขบริเวณ</div>
                            <div class="text-xl font-extrabold text-slate-800">${escapeHtml(dpt.zone_code || 'ไม่พบข้อมูล')}</div>
                            <p class="text-xs text-slate-600 mt-2">${route.plan_name ? escapeHtml(route.plan_name) : 'ยังไม่พบชื่อผังเมือง'}</p>
                            <p class="text-xs text-slate-600 mt-2">${route.color_source?.includes('PDF')?'สีอ้างอิงจากบัญชีสี PDF ของผังที่ตรงกัน (ยังต้องยืนยันฉบับปัจจุบัน)':'ข้อมูลพิกัดจุดเดียว'}</p>
                            ${route.color_evidence_pdf ? '<a class="text-xs underline text-blue-800" href="http://127.0.0.1:5000'+(route.color_evidence_pdf==='/api/v1/legal/pdf/PT_TKL_AMEND_2568#page=1'?'/api/v1/legal/pdf/PT_TKL_AMEND_2568#page=1':'/api/v1/legal/pdf/PT_TKL_AMEND_2565#page=3')+'" target="_blank" rel="noopener noreferrer">เปิดแผนที่และบัญชีสี PDF</a>' : ''}
                            ${!complete ? '<p class="text-sm text-amber-800 mt-2">'+escapeHtml(result.message || 'ข้อมูลสีหรือหมายเลขไม่ครบ ต้องตรวจสอบ DPT อีกครั้ง')+'</p><a class="text-xs underline text-blue-800" href="https://landuseplan.dpt.go.th/map/" target="_blank" rel="noopener noreferrer">ตรวจสอบเว็บไซต์ DPT</a><p class="text-xs mt-1">หากตรวจสีด้วยตนเองแล้ว ให้เปิด Legal RAG และเลือกแท็บ กรอกผังเอง</p>' : ''}
                        </div>
                        <button class="w-full bg-blue-900 text-white p-3 rounded-lg font-bold" id="planning-legal-rag-btn" ${complete?'':'disabled style="opacity:0.5;cursor:not-allowed"'}>${complete?'ตรวจ PDF กฎหมาย':'รอข้อมูลสีและหมายเลขครบ'}</button>
                    </div>`;
                document.getElementById('planning-legal-rag-btn')?.addEventListener('click',()=>window.dispatchEvent(new CustomEvent('land-measure-legal-ready')));
            } else {
                content.innerHTML = `<p class="text-xs text-gray-600">${escapeHtml(result.message || 'ไม่พบข้อมูลผลลัพธ์')}</p>`;
            }
            panel.classList.remove('hidden');
        }

        async function pollPlanningJob(jobId) {
            let lastResult = null;
            for (let i = 0; i < 240; i++) {
                const response = await fetch(`http://127.0.0.1:5000/job-status/${jobId}`);
                const status = await response.json();

                const progressValue = status.progress ?? status.percent ?? 0;
                setPlanningProgress(progressValue, status.message || 'กำลังประมวลผล...');

                const isDone = status.status === 'done' || status.done === true;
                const isError = status.status === 'error' || status.error;

                if (isError) {
                    throw new Error(status.error || status.message || "ประมวลผลไม่สำเร็จ");
                }
                if (isDone) {
                    lastResult = status.result || status.data || status;
                    setPlanningProgress(100, 'ดำเนินการแล้ว กำลังแสดงผลลัพธ์...');
                    return lastResult;
                }

                await new Promise(resolve => setTimeout(resolve, 1000));
            }
            throw new Error('หมดเวลารอผลลัพธ์จาก Selenium server');
        }

        async function openDptCoordinateSearch() {
            const coord = getCenterCoordinateValues();
            if (!coord) return;

            const revision = legalParcelRevision;
            const geometry = getLegalGeometry();
            try {
                resetPlanningResult();
                window.dispatchEvent(new CustomEvent('land-measure-parcel-changed'));
                setPlanningProgress(5, 'เริ่มส่งพิกัดไปยัง Selenium server...');
                showMessage('กำลังตรวจสอบการใช้งาน...');
                const resultPanel = document.getElementById('planning-result-panel');
                if (resultPanel) resultPanel.classList.add('hidden');

                const response = await fetch('http://127.0.0.1:5000/open-dpt', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        lat: coord.lat,
                        lng: coord.lng,
                        geometry
                    })
                });

                const started = await response.json();

                if (!response.ok || !started.success) {
                    throw new Error(started.message || 'เริ่มประมวลผลไม่สำเร็จ');
                }

                let result;
                if (started.job_id) {
                    result = await pollPlanningJob(started.job_id);
                } else {
                    // Backward compatibility for an older synchronous server.
                    result = started;
                    setPlanningProgress(100, 'ดำเนินการแล้ว กำลังแสดงผลลัพธ์...');
                }

                if (revision !== legalParcelRevision) {
                    hidePlanningProgress(0);
                    return; // Parcel changed while selenium was running
                }
                if (result && result.success !== false) {
                    latestDptJobId = result.provider === 'dpt' && result.found && result.dpt?.zone_code && result.dpt?.zone_color && !result.dpt?.routing?.legend_conflict ? (started.job_id || null) : null;
                    window.dispatchEvent(new CustomEvent('land-measure-parcel-changed'));
                    result.request_coordinate = { lat: coord.lat, lng: coord.lng };
                    renderPlanningResult(result);
                    hidePlanningProgress();
                    if (latestDptJobId) window.dispatchEvent(new CustomEvent('land-measure-legal-ready'));

                    const provider = String(result.provider || result.source || '').toLowerCase();
                    if (provider === 'bma') {
                        showMessage('ตรวจสอบการใช้งานแล้ว และแสดงข้อมูลผังเมือง กทม. บนหน้าเว็บไซต์แล้ว');
                    } else {
                        showMessage(result.found === false ? (result.message || 'ไม่พบข้อมูล DPT') : 'ตรวจสอบสีและหมายเลขแล้ว → Legal RAG');
                    }
                } else {
                    throw new Error((result && result.message) || 'ค้นหาไม่สำเร็จ');
                }
            } catch (error) {
                console.error('Planning search error:', error);
                setPlanningProgress(100, `เกิดข้อผิดพลาด: ${error.message}`);
                showMessage('ตรวจสอบไม่สำเร็จ กรุณาดูหน้าต่าง Flask/Selenium');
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
                
                currentPolygonCoords = layer.getLatLngs()[0]; // Save for 3D
                invalidateLegalParcel();
                document.getElementById('btn-3d').classList.remove('hidden'); // Show 3D button
                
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
            document.getElementById('btn-3d').classList.add('hidden'); // Hide 3D button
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
            selectedSegmentIndex = null;
            centerCoordinateMarker = null;
            latestCenterLatitude = null;
            latestCenterLongitude = null;
        }



        function resetAll() {
            try {
                if (isInline3DActive) {
                    close3DModel();
                }
            } catch (e) {}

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

            const btn3d = document.getElementById('btn-3d');
            if (btn3d) btn3d.classList.add('hidden');

            currentPolygonCoords = null;
            selectedFrontageLabel = null;
            selectedSegmentIndex = null;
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

        // Search Location Function (Free Geocoding via Nominatim OpenStreetMap)
        async function searchLocation() {
            const query = document.getElementById('searchInput').value.trim();
            if (!query) {
                showMessage("Please enter a location to search.");
                return;
            }

            showMessage("Searching...");

            try {
                // Fetch data from Nominatim API
                const response = await fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(query)}&limit=1`);
                const data = await response.json();

                if (data && data.length > 0) {
                    const lat = parseFloat(data[0].lat);
                    const lon = parseFloat(data[0].lon);
                    const displayName = data[0].display_name || query;
                    const shortName = displayName.split(',')[0];

                    // Fly to location
                    map.flyTo([lat, lon], 17, {
                        animate: true,
                        duration: 1.5
                    });

                    // Add / replace searched location marker
                    if (searchLocationMarker) {
                        map.removeLayer(searchLocationMarker);
                        searchLocationMarker = null;
                    }

                    searchLocationMarker = L.marker([lat, lon], {
                        title: shortName
                    }).addTo(map);

                    searchLocationMarker
                        .bindPopup(`
                            <div style="min-width:180px">
                                <strong>${escapeHtml(shortName)}</strong><br>
                                <span style="font-size:12px;color:#666;">${escapeHtml(displayName)}</span><br>
                                <span style="font-size:12px;color:#2563eb;">Lat: ${lat.toFixed(6)}, Lng: ${lon.toFixed(6)}</span>
                            </div>
                        `)
                        .openPopup();

                    showMessage(`Found: ${shortName}`);
                } else {
                    showMessage("Location not found. Try a different term.");
                }
            } catch (error) {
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

        // ==========================================
        // Inline 3D Building Simulation (Three.js)
        // โหมด 3D จะใช้ภาพแผนที่จริงปัจจุบันเป็นพื้น แล้ววางอาคารในกรอบ Polygon
        // ==========================================
        let scene, camera, renderer, controls, buildingMesh, groundMesh, boundaryMesh;
        let is3DInitialized = false;
        let topCenterVector = null;
        let isInline3DActive = false;
        let buildingRotationZ = 0;
        let mapTextureCanvas = null;
        let cameraViewState = null;
        let cameraYawDeg = 315;
        let cameraElevationDeg = 55;
        const VISUAL_HEIGHT_RATIO = 5 / 14; // ย่อความสูงให้ 14 เมตร แสดงผลประมาณ 5 เมตร เพื่อให้ดูสมส่วนกับแผนที่

        async function show3DModel() {
            if (!currentPolygonCoords || currentPolygonCoords.length < 3) {
                showMessage("กรุณาวาดขอบเขตพื้นที่ก่อน");
                return;
            }

            showMessage("กำลังสร้าง 3D บนที่ดินจริง...");

            // จับภาพแผนที่ปัจจุบันก่อนเปิด overlay เพื่อเอามาเป็นพื้น 3D
            mapTextureCanvas = await captureMapFor3D();

            const overlay = document.getElementById('three-overlay');
            overlay.classList.remove('hidden');
            overlay.classList.add('pointer-events-auto');
            document.body.classList.add('three-mode');
            minimizeLandMeasurePanel();
            isInline3DActive = true;

            // ล็อก Leaflet ไว้ เพราะตอนนี้ใช้ภาพแผนที่เป็นพื้นใน Three.js แล้ว
            map.dragging.disable();
            map.scrollWheelZoom.disable();
            map.doubleClickZoom.disable();
            map.touchZoom.disable();

            init3DViewer();
            buildBuildingFromCoords(currentPolygonCoords);
            showMessage("สร้าง 3D บนกรอบที่ดินแล้ว สามารถลากเพื่อหมุนได้");
        }
        
        function close3DModel() {
            const overlay = document.getElementById('three-overlay');
            overlay.classList.add('hidden');
            overlay.classList.remove('pointer-events-auto');
            document.body.classList.remove('three-mode');
            restoreLandMeasurePanel();
            isInline3DActive = false;

            map.dragging.enable();
            map.scrollWheelZoom.enable();
            map.doubleClickZoom.enable();
            map.touchZoom.enable();
        }

        async function captureMapFor3D() {
            const mapEl = document.getElementById('map');
            try {
                return await html2canvas(mapEl, {
                    useCORS: true,
                    allowTaint: true,
                    backgroundColor: null,
                    logging: false,
                    width: mapEl.clientWidth,
                    height: mapEl.clientHeight,
                    scale: 1
                });
            } catch (err) {
                console.warn('Map capture failed, using transparent ground.', err);
                return null;
            }
        }

        function init3DViewer() {
            const container = document.getElementById('3d-container');

            if (is3DInitialized) {
                resize3DRenderer();
                return;
            }
            
            scene = new THREE.Scene();
            scene.background = null;
            
            camera = new THREE.PerspectiveCamera(42, container.clientWidth / container.clientHeight, 0.1, 10000);

            renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
            renderer.setClearColor(0x000000, 0);
            renderer.setSize(container.clientWidth, container.clientHeight);
            renderer.setPixelRatio(window.devicePixelRatio || 1);
            renderer.shadowMap.enabled = true;
            renderer.domElement.style.position = 'absolute';
            renderer.domElement.style.inset = '0';
            renderer.domElement.style.pointerEvents = 'auto';
            container.appendChild(renderer.domElement);

            controls = new THREE.OrbitControls(camera, renderer.domElement);
            controls.enableDamping = true;
            controls.dampingFactor = 0.06;
            controls.enablePan = true;
            controls.autoRotate = false;
            controls.minDistance = 80;
            controls.maxDistance = 4000;
            controls.screenSpacePanning = false;
            // ป้องกันการหมุนกล้องลงไปใต้พื้นแผนที่
            controls.minPolarAngle = 0.08;
            controls.maxPolarAngle = Math.PI / 2 - 0.08;

            // ให้แกน Z เป็นแนวตั้ง เพื่อหมุนดูอาคารเหมือนโมเดลบนพื้น
            camera.up.set(0, 0, 1);
            controls.object.up.set(0, 0, 1);
            
            const ambientLight = new THREE.AmbientLight(0xffffff, 0.82);
            scene.add(ambientLight);

            const directionalLight = new THREE.DirectionalLight(0xffffff, 0.95);
            directionalLight.position.set(250, -400, 700);
            directionalLight.castShadow = true;
            scene.add(directionalLight);

            is3DInitialized = true;
            animate3D();
            window.addEventListener('resize', resize3DRenderer);
        }

        function clampCameraAboveGround() {
            if (!camera || !controls) return;
            const minCameraHeight = 35;
            if (camera.position.z < minCameraHeight) {
                camera.position.z = minCameraHeight;
                camera.lookAt(controls.target);
            }
        }

        function toggleCameraControlPanel() {
            const body = document.getElementById('camera-control-body');
            const icon = document.getElementById('camera-control-chevron');
            const isHidden = body.classList.toggle('hidden');
            icon.classList.toggle('fa-chevron-down', isHidden);
            icon.classList.toggle('fa-chevron-up', !isHidden);
        }

        function applyCameraPreset(preset) {
            if (!cameraViewState) return;
            const presets = {
                bird: { yaw: cameraYawDeg, elevation: 82, distance: 1.05 },
                iso: { yaw: 315, elevation: 55, distance: 1.65 },
                front: { yaw: 270, elevation: 34, distance: 1.55 },
                side: { yaw: 0, elevation: 34, distance: 1.55 },
                perspective: { yaw: 300, elevation: 48, distance: 1.9 }
            };
            const cfg = presets[preset] || presets.iso;
            cameraYawDeg = cfg.yaw;
            cameraElevationDeg = cfg.elevation;
            const angleInput = document.getElementById('cameraAngle');
            const angleText = document.getElementById('camera-angle-value');
            if (angleInput) angleInput.value = cameraYawDeg;
            if (angleText) angleText.innerText = `${Math.round(cameraYawDeg)}°`;
            setCameraByAngles(cameraYawDeg, cameraElevationDeg, cfg.distance);
        }

        function setCameraAngleFromInput(value) {
            if (!cameraViewState) return;
            cameraYawDeg = parseFloat(value) || 0;
            const angleText = document.getElementById('camera-angle-value');
            const presetSelect = document.getElementById('cameraPreset');
            if (angleText) angleText.innerText = `${Math.round(cameraYawDeg)}°`;
            if (presetSelect) presetSelect.value = 'perspective';
            setCameraByAngles(cameraYawDeg, cameraElevationDeg, 1.75);
        }

        function setCameraByAngles(yawDeg, elevationDeg, distanceMultiplier = 1.65) {
            if (!camera || !controls || !cameraViewState) return;
            const target = cameraViewState.target;
            const distance = Math.max(cameraViewState.maxDim * distanceMultiplier, 180);
            const yaw = THREE.MathUtils.degToRad(yawDeg);
            const elevation = THREE.MathUtils.degToRad(elevationDeg);
            const horizontal = distance * Math.cos(elevation);

            camera.position.set(
                target.x + Math.cos(yaw) * horizontal,
                target.y + Math.sin(yaw) * horizontal,
                target.z + Math.sin(elevation) * distance
            );
            camera.lookAt(target);
            controls.target.copy(target);
            controls.update();
        }

        function getMetersToPixels(latlngs, screenPoints) {
            const ratios = [];
            for (let i = 0; i < latlngs.length; i++) {
                const j = (i + 1) % latlngs.length;
                const meters = map.distance(latlngs[i], latlngs[j]);
                const pixels = Math.hypot(screenPoints[j].x - screenPoints[i].x, screenPoints[j].y - screenPoints[i].y);
                if (meters > 0 && pixels > 0) ratios.push(pixels / meters);
            }
            if (!ratios.length) return 1;
            ratios.sort((a, b) => a - b);
            return ratios[Math.floor(ratios.length / 2)];
        }

        function resize3DRenderer() {
            if (!renderer || !camera) return;
            const container = document.getElementById('3d-container');
            camera.aspect = container.clientWidth / container.clientHeight;
            camera.updateProjectionMatrix();
            renderer.setSize(container.clientWidth, container.clientHeight);
        }

        function animate3D() {
            requestAnimationFrame(animate3D);
            if (!renderer || !scene || !camera) return;
            controls.update();
            clampCameraAboveGround();
            renderer.render(scene, camera);

            const labelDiv = document.getElementById('building-label');
            const container = document.getElementById('3d-container');
            if (topCenterVector && isInline3DActive) {
                const vector = topCenterVector.clone();
                if (buildingMesh) buildingMesh.localToWorld(vector);
                vector.project(camera);
                if (vector.z > 1) {
                    labelDiv.classList.add('hidden');
                } else {
                    labelDiv.classList.remove('hidden');
                    const x = (vector.x * 0.5 + 0.5) * container.clientWidth;
                    const y = (vector.y * -0.5 + 0.5) * container.clientHeight;
                    labelDiv.style.left = `${x}px`;
                    labelDiv.style.top = `${y - 38}px`;
                }
            } else {
                labelDiv.classList.add('hidden');
            }
        }

        function disposeObject(obj) {
            if (!obj) return;
            obj.traverse(child => {
                if (child.geometry) child.geometry.dispose();
                if (child.material) {
                    if (Array.isArray(child.material)) child.material.forEach(m => m.dispose());
                    else child.material.dispose();
                }
            });
            scene.remove(obj);
        }

        function buildBuildingFromCoords(latlngs) {
            disposeObject(buildingMesh);
            disposeObject(groundMesh);
            disposeObject(boundaryMesh);

            const container = document.getElementById('3d-container');
            const w = container.clientWidth;
            const h = container.clientHeight;

            // ใช้พิกัดหน้าจอจริงของ Leaflet เพื่อให้ฐานอาคารตรงกับกรอบที่วาด
            const screenPoints = latlngs.map(ll => map.latLngToContainerPoint(ll));
            const xs = screenPoints.map(p => p.x);
            const ys = screenPoints.map(p => p.y);
            const minX = Math.min(...xs), maxX = Math.max(...xs);
            const minY = Math.min(...ys), maxY = Math.max(...ys);
            const centerX = (minX + maxX) / 2;
            const centerY = (minY + maxY) / 2;
            const width = maxX - minX;
            const depth = maxY - minY;
            const maxDim = Math.max(width, depth, 120);

            // สร้างพื้นภาพแผนที่จริงทั้งหน้าจอเป็น plane ใน Three.js
            const groundGeo = new THREE.PlaneGeometry(w, h);
            let groundMat;
            if (mapTextureCanvas) {
                const texture = new THREE.CanvasTexture(mapTextureCanvas);
                texture.minFilter = THREE.LinearFilter;
                texture.magFilter = THREE.LinearFilter;
                groundMat = new THREE.MeshBasicMaterial({ map: texture, side: THREE.DoubleSide });
            } else {
                groundMat = new THREE.MeshBasicMaterial({ color: 0x111827, transparent: true, opacity: 0.15, side: THREE.DoubleSide });
            }
            groundMesh = new THREE.Mesh(groundGeo, groundMat);
            groundMesh.position.set(w / 2, -h / 2, 0);
            scene.add(groundMesh);

            buildingMesh = new THREE.Group();

            // แปลง Polygon เป็น Shape ของอาคาร โดย x/y ตรงกับ pixel บนแผนที่ และ z เป็นความสูง
            const shape = new THREE.Shape();
            screenPoints.forEach((p, i) => {
                if (i === 0) shape.moveTo(p.x, -p.y);
                else shape.lineTo(p.x, -p.y);
            });
            shape.closePath();

            const floorHeight = parseFloat(document.getElementById('floorHeight').value) || 3.5;
            const totalFloors = parseInt(document.getElementById('numFloors').value) || 4;
            const buildingHeightMeters = floorHeight * totalFloors;

            // ย่อ scale ความสูงของ 3D ให้สมส่วนกับแผนที่จริง
            // ตัวอย่าง: อาคารจริงสูง 14 ม. จะแสดงผลประมาณ 5 ม. ในโมเดล
            const metersToPixels = getMetersToPixels(latlngs, screenPoints);
            const visualHeightMeters = buildingHeightMeters * VISUAL_HEIGHT_RATIO;
            const buildingHeight = Math.max(10, visualHeightMeters * metersToPixels);
            const visualFloorHeight = buildingHeight / totalFloors;

            document.getElementById('building-label').innerText = `${totalFloors} ชั้น (${buildingHeightMeters.toFixed(1)} ม.)`;

            const geometry = new THREE.ExtrudeGeometry(shape, {
                depth: buildingHeight,
                bevelEnabled: false
            });

            const material = new THREE.MeshPhysicalMaterial({
                color: 0x1e88ff,
                metalness: 0.08,
                roughness: 0.33,
                transparent: true,
                opacity: 0.76,
                side: THREE.DoubleSide
            });

            const mainMesh = new THREE.Mesh(geometry, material);
            mainMesh.castShadow = true;
            buildingMesh.add(mainMesh);

            const edgeMaterial = new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95 });
            buildingMesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(geometry), edgeMaterial));

            // เส้นแบ่งชั้นสีขาว: วาดเส้นรอบอาคารทุกระดับชั้นให้เห็นชัดบนตัวตึก
            const floorShapeGeo = new THREE.ShapeGeometry(shape);
            const floorEdgesGeo = new THREE.EdgesGeometry(floorShapeGeo);
            const floorMaterial = new THREE.LineBasicMaterial({
                color: 0xffffff,
                transparent: true,
                opacity: 0.98
            });
            for (let i = 1; i < totalFloors; i++) {
                const floorLine = new THREE.LineSegments(floorEdgesGeo.clone(), floorMaterial.clone());
                floorLine.position.z = i * visualFloorHeight;
                buildingMesh.add(floorLine);
            }

            // เส้นขอบที่ดินสีเหลืองตามกรอบที่วาดไว้
            const boundaryGeo = new THREE.BufferGeometry();
            const boundaryVertices = [];
            screenPoints.forEach(p => boundaryVertices.push(p.x, -p.y, 3));
            boundaryVertices.push(screenPoints[0].x, -screenPoints[0].y, 3);
            boundaryGeo.setAttribute('position', new THREE.Float32BufferAttribute(boundaryVertices, 3));
            boundaryMesh = new THREE.Line(boundaryGeo, new THREE.LineBasicMaterial({ color: 0xffd400, linewidth: 4 }));
            scene.add(boundaryMesh);

            // หมุนอาคารรอบจุดกลางได้ โดยยังอยู่บนที่ดิน
            buildingMesh.position.set(centerX, -centerY, 0);
            buildingMesh.rotation.z = buildingRotationZ;
            buildingMesh.children.forEach(child => {
                child.geometry.translate(-centerX, centerY, 0);
            });
            scene.add(buildingMesh);

            topCenterVector = new THREE.Vector3(0, 0, buildingHeight + 18);

            // ตั้งกล้องด้วย preset/slider เพื่อให้เลือก Bird Eye, ISO หรือมุมอื่นได้
            const target = new THREE.Vector3(centerX, -centerY, buildingHeight / 3);
            cameraViewState = { target, maxDim, buildingHeight };
            const presetSelect = document.getElementById('cameraPreset');
            applyCameraPreset(presetSelect ? presetSelect.value : 'iso');
        }

        function rotateBuilding(degrees) {
            if (!buildingMesh) return;
            buildingRotationZ += THREE.MathUtils.degToRad(degrees);
            buildingMesh.rotation.z = buildingRotationZ;
            showMessage(`หมุนอาคาร ${degrees > 0 ? 'ขวา' : 'ซ้าย'} ${Math.abs(degrees)}°`);
        }
        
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
        window.getCurrentLocation = getCurrentLocation;
        window.resetAll = resetAll;
        window.togglePlanningResultPanel = togglePlanningResultPanel;
        window.exportPlanningPdf = exportPlanningPdf;
        window.clearMap = clearMap;
        window.startDrawingLand = startDrawingLand;
        window.startDrawingRoad = startDrawingRoad;
        window.refreshCurrentMapTiles = refreshCurrentMapTiles;
        window.searchLocation = searchLocation;
        window.show3DModel = show3DModel;
        window.close3DModel = close3DModel;
        window.togglePanel = togglePanel;
        window.toggleCameraControlPanel = toggleCameraControlPanel;
        window.applyCameraPreset = applyCameraPreset;
        window.setCameraAngleFromInput = setCameraAngleFromInput;
        window.rotateBuilding = rotateBuilding;
