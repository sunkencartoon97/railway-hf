document.addEventListener("DOMContentLoaded", function () {
    console.log("🚀 RailConnect System Initialized");
    
    // 1. Auto-load stations when the page opens
    loadStations();
    
    // 2. Set 'Date' input to today's date by default & block past dates
    const dateInput = document.getElementById('journey-date');
    if (dateInput) {
        const today = new Date().toISOString().split("T")[0];
        dateInput.value = today;
        dateInput.min = today; 
    }
});

// --- FUNCTION: FETCH STATIONS FROM DB ---
async function loadStations() {
    const fromSelect = document.getElementById('from-station');
    const toSelect = document.getElementById('to-station');

    // Only run if these elements exist on the page
    if (!fromSelect || !toSelect) return;

    try {
        const response = await fetch('/api/get_stations');
        const data = await response.json();

        if (data.success) {
            // Clear dummy options
            fromSelect.innerHTML = '<option value="" disabled selected>Select Origin</option>';
            toSelect.innerHTML = '<option value="" disabled selected>Select Destination</option>';

            data.stations.forEach(station => {
                // Create Option Element
                const option = document.createElement('option');
                option.value = station.station_code; // e.g., 'DEL'
                option.textContent = `${station.station_name} (${station.station_code})`; // e.g. "Delhi (DEL)"
                
                // Append to both dropdowns
                fromSelect.appendChild(option);
                toSelect.appendChild(option.cloneNode(true));
            });
            console.log(`✅ Loaded ${data.stations.length} stations from Database.`);
        } else {
            console.error("❌ Failed to load stations:", data.message);
        }
    } catch (error) {
        console.error("❌ Network Error loading stations:", error);
        // Fallback if DB fails (So it doesn't look broken)
        fromSelect.innerHTML = '<option value="DEL">Delhi (DEL)</option><option value="MUM">Mumbai (MUM)</option>';
        toSelect.innerHTML = '<option value="DEL">Delhi (DEL)</option><option value="MUM">Mumbai (MUM)</option>';
    }
}

// --- FUNCTION: HANDLE SEARCH FORM ---
function searchTrains(event) {
    event.preventDefault(); // Stop page reload

    const from = document.getElementById('from-station').value;
    const to = document.getElementById('to-station').value;
    const date = document.getElementById('journey-date').value;

    // Validation
    if (!from || !to) {
        alert("Please select both Source and Destination stations.");
        return;
    }
    if (from === to) {
        alert("Source and Destination cannot be the same!");
        return;
    }

    // Redirect to the results page
    window.location.href = `/search?from=${from}&to=${to}&date=${date}`;
}