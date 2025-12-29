document.addEventListener("DOMContentLoaded", function () {
    // 1. Get Params
    const params = new URLSearchParams(window.location.search);
    const fromStation = params.get('from');
    const toStation = params.get('to');
    const date = params.get('date');

    // Update Header Text
    const header = document.getElementById("search-criteria");
    if (header) {
        if (fromStation && toStation) {
            header.innerText = `${fromStation} → ${toStation}`;
        } else {
            header.innerText = "Invalid Search";
        }
    }

    if (fromStation && toStation) {
        // A. Fetch Trains & Build Cards
        fetch(`/api/search_trains?from=${fromStation}&to=${toStation}`)
            .then(res => res.json())
            .then(data => {
                const container = document.getElementById("train-results-area");
                if (!container) return;

                container.innerHTML = ""; // Clear loader

                if (data.length === 0) {
                    container.innerHTML = `
                        <div class="glass-card" style="padding: 4rem; text-align: center; color: var(--color-text-secondary);">
                            <i class="fas fa-exclamation-circle fa-2x" style="opacity: 0.5; margin-bottom: 1rem;"></i>
                            <p>No direct trains found for this route in our system.</p>
                        </div>`;
                    return;
                }

                // GENERATE A CARD FOR EACH TRAIN
                data.forEach(train => {
                    const pathInfo = train.fastest_path_found || "Direct Route";
                    
                    const cardHTML = `
                        <div class="train-card">
                            <div class="card-top">
                                <!-- Left: Identity -->
                                <div class="train-identity">
                                    <span class="train-name">${train.train_name}</span>
                                    <span class="train-number">#${train.train_number}</span>
                                </div>

                                <!-- Center: Time Visual -->
                                <div class="journey-timeline">
                                    <div class="time-group">
                                        <span class="time-big">${train.departure_time}</span>
                                        <span class="station-code">${fromStation}</span>
                                    </div>
                                    
                                    <div class="duration-bar">
                                        <span class="duration-text">8h 00m</span>
                                        <div class="line-graphic"></div>
                                    </div>

                                    <div class="time-group">
                                        <span class="time-big">${train.arrival_time}</span>
                                        <span class="station-code">${toStation}</span>
                                    </div>
                                </div>

                                <!-- Right: Price & Action -->
                                <div class="booking-action">
                                    <div style="text-align:right;">
                                        <div class="price-tag">₹${train.base_fare.toFixed(2)}</div>
                                        <div class="price-sub">per person</div>
                                    </div>
                                    <a href="/book-ticket?train=${train.train_number}&date=${date}" class="btn-book-now">
                                        Select
                                    </a>
                                </div>
                            </div>

                            <!-- Bottom: Path Info -->
                            <div class="card-bottom">
                                <i class="fas fa-route route-icon"></i>
                                <span style="color: var(--color-text-primary); font-weight:500;">Path:</span>
                                <span>${pathInfo}</span>
                            </div>
                        </div>
                    `;
                    
                    container.innerHTML += cardHTML;
                });
            })
            .catch(err => {
                console.error("Train Fetch Error:", err);
                const container = document.getElementById("train-results-area");
                container.innerHTML = `<div class="glass-card" style="padding: 2rem; text-align: center; color: var(--color-accent-red);">Error fetching trains. Please try again.</div>`;
            });

        // B. Fetch Map
        fetch(`/api/get_route_map?from=${fromStation}&to=${toStation}`)
            .then(res => res.text())
            .then(html => {
                const mapBox = document.getElementById("map-container");
                if (mapBox) {
                    if (html.includes("Error") || html.includes("not found")) {
                        mapBox.innerHTML = `<div style="display:flex;justify-content:center;align-items:center;height:100%;color:var(--color-accent-red);">${html}</div>`;
                    } else {
                        mapBox.innerHTML = html;
                    }
                }
            });
    }
});