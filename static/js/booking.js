document.addEventListener("DOMContentLoaded", function () {
    const params = new URLSearchParams(window.location.search);
    const trainNum = params.get('train');
    const date = params.get('date');
    const baseFare = 500;
    
    // GET CSRF TOKEN FROM META TAG
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const csrfToken = csrfMeta ? csrfMeta.getAttribute('content') : '';

    const mapSection = document.getElementById('visual-seat-map');
    const mapGrid = document.getElementById('coach-grid');
    const toggleBtn = document.getElementById('toggle-seat-map');
    const passengerList = document.getElementById('passenger-list');

    if(document.getElementById('train-number')) {
        document.getElementById('train-number').value = trainNum;
        document.getElementById('journey-date').value = date;
    }
    
    // Initialize
    addPassengerRow(1);
    updateTotal();

    let selectedSeats = [];

    // --- SEAT MAP LOGIC ---
    if(toggleBtn) {
        toggleBtn.addEventListener('click', () => {
            if (mapSection.style.display === 'none' || mapSection.style.display === '') {
                mapSection.style.display = 'block';
                loadSeatMap();
                toggleBtn.innerHTML = '<i class="fas fa-times"></i> Close Map';
            } else {
                mapSection.style.display = 'none';
                toggleBtn.innerHTML = '<i class="fas fa-th"></i> Select Seats on Map';
            }
        });
    }

    async function loadSeatMap() {
        try {
            const res = await fetch(`/api/get_seat_map?train_number=${trainNum}&date=${date}`);
            const data = await res.json();
            if (data.success) renderCoach(data.seats);
            else mapGrid.innerHTML = `<p style="color:red;">${data.message}</p>`;
        } catch (err) { console.error(err); }
    }

    function renderCoach(seats) {
        mapGrid.innerHTML = '';
        let compartmentDiv = document.createElement('div');
        compartmentDiv.className = 'compartment';
        
        seats.forEach((seat, index) => {
            // New compartment every 8 seats
            if (index > 0 && index % 8 === 0) {
                mapGrid.appendChild(compartmentDiv);
                compartmentDiv = document.createElement('div');
                compartmentDiv.className = 'compartment';
            }
            
            const seatDiv = document.createElement('div');
            seatDiv.className = `seat ${seat.status} berth-${seat.berth_type}`;
            seatDiv.innerHTML = `<span>${seat.seat_number}</span><small>${seat.berth_type.substring(0,2)}</small>`;
            
            if (selectedSeats.find(s => s.id === seat.seat_id)) seatDiv.classList.add('selected');
            
            if (seat.status === 'available') {
                seatDiv.addEventListener('click', () => toggleSeatSelection(seat, seatDiv));
            }
            compartmentDiv.appendChild(seatDiv);
        });
        mapGrid.appendChild(compartmentDiv);
    }

    function toggleSeatSelection(seat, div) {
        const index = selectedSeats.findIndex(s => s.id === seat.seat_id);
        if (index > -1) { 
            selectedSeats.splice(index, 1); 
            div.classList.remove('selected'); 
        } else {
            if (selectedSeats.length >= 6) { alert("Max 6 seats."); return; }
            selectedSeats.push({ id: seat.seat_id, number: seat.seat_number, type: seat.berth_type });
            div.classList.add('selected');
        }
    }

    const confirmBtn = document.getElementById('confirm-seats-btn');
    if(confirmBtn) {
        confirmBtn.addEventListener('click', () => {
            passengerList.innerHTML = '';
            selectedSeats.forEach((seat, idx) => addPassengerRow(idx + 1, seat));
            if (selectedSeats.length === 0) addPassengerRow(1);
            
            mapSection.style.display = 'none';
            toggleBtn.innerHTML = '<i class="fas fa-th"></i> Change Seats';
            updateTotal();
        });
    }

    // --- PASSENGER ROW LOGIC (FIXED) ---
    function addPassengerRow(idx, prefillSeat = null) {
        const div = document.createElement('div');
        div.className = 'passenger-row glass-card';
        div.style = "padding:1.5rem; background: rgba(13, 18, 28, 0.5); margin-bottom: 1rem; border-radius:12px; border:1px solid var(--glass-border);";
        
        let seatInfo = prefillSeat ? `<span style="color:var(--secondary); float:right; font-size:0.9rem;"><i class="fas fa-chair"></i> Seat: ${prefillSeat.number} (${prefillSeat.type})</span>` : '';
        
        // LOGIC FIX: If seat is prefilled, lock the dropdown. If not, show ALL options.
        let berthOptionsHTML = '';
        if (prefillSeat) {
            berthOptionsHTML = `<option value="${prefillSeat.type}" selected>${prefillSeat.type} (Selected)</option>`;
        } else {
            berthOptionsHTML = `
                <option value="Any">No Preference</option>
                <option value="Lower">Lower Berth</option>
                <option value="Middle">Middle Berth</option>
                <option value="Upper">Upper Berth</option>
                <option value="Side Lower">Side Lower</option>
                <option value="Side Upper">Side Upper</option>
            `;
        }

        div.innerHTML = `
            <div style="margin-bottom:1rem; display:flex; justify-content:space-between; align-items:center;">
                <h4 style="color:var(--text-main); font-size:1.1rem;">Traveler ${idx} ${seatInfo}</h4>
                ${idx > 1 ? '<i class="fas fa-times remove-btn" style="color:var(--danger); cursor:pointer;" title="Remove"></i>' : '<i class="fas fa-user-circle" style="color:var(--text-muted);"></i>'}
            </div>
            <div style="display:grid; grid-template-columns: 2fr 1fr 1fr 1fr; gap: 1rem;">
                <div class="input-group">
                    <label>Full Name</label>
                    <input type="text" class="input-field p-name" placeholder="Name" required>
                </div>
                <div class="input-group">
                    <label>Age</label>
                    <input type="number" class="input-field p-age" placeholder="Age" min="5" max="120" required>
                </div>
                <div class="input-group">
                    <label>Gender</label>
                    <select class="input-field p-gender">
                        <option value="M">Male</option>
                        <option value="F">Female</option>
                        <option value="O">Other</option>
                    </select>
                </div>
                <div class="input-group">
                    <label>Berth Preference</label>
                    <select class="input-field p-pref" ${prefillSeat ? 'readonly' : ''}>
                        ${berthOptionsHTML}
                    </select>
                </div>
                <input type="hidden" class="p-seat-id" value="${prefillSeat ? prefillSeat.id : ''}">
            </div>
        `;

        // Add remove functionality for rows > 1
        if (idx > 1) {
            const removeBtn = div.querySelector('.remove-btn');
            removeBtn.addEventListener('click', () => {
                div.remove();
                updateTotal();
            });
        }

        passengerList.appendChild(div);
    }

    const addBtn = document.getElementById('add-passenger-btn');
    if(addBtn) {
        addBtn.addEventListener('click', function() {
            if (passengerList.children.length >= 6) return alert("Max 6 passengers.");
            addPassengerRow(passengerList.children.length + 1);
            updateTotal();
        });
    }

    function updateTotal() {
        const count = document.querySelectorAll('.passenger-row').length || 1;
        const totalDisp = document.getElementById('total-fare-display');
        if(totalDisp) totalDisp.innerText = (count * baseFare).toFixed(2);
    }

    // --- FORM SUBMISSION ---
    const form = document.getElementById('booking-form');
    if(form) {
        form.addEventListener('submit', async function(e) {
            e.preventDefault();
            const passengers = [];
            
            // Validation & Data Collection
            let hasError = false;
            document.querySelectorAll('.passenger-row').forEach(row => {
                const name = row.querySelector('.p-name').value;
                const age = row.querySelector('.p-age').value;
                
                if(name.length < 3) { alert("Name too short"); hasError=true; return; }
                if(age < 5 || age > 120) { alert("Invalid Age"); hasError=true; return; }

                passengers.push({
                    name: name,
                    age: age,
                    gender: row.querySelector('.p-gender').value,
                    preference: row.querySelector('.p-pref').value,
                    forced_seat_id: row.querySelector('.p-seat-id').value || null 
                });
            });

            if(hasError) return;

            const btn = this.querySelector("button[type=submit]");
            const originalText = btn.innerHTML;
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Reserving...';
            btn.disabled = true;

            try {
                const res = await fetch("/api/book_ticket", {
                    method: "POST",
                    headers: { 
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrfToken 
                    },
                    body: JSON.stringify({
                        train_number: trainNum, 
                        journey_date: date,
                        seat_class: "Sleeper", 
                        passengers: passengers,
                        total_fare: passengers.length * baseFare
                    })
                });
                
                const data = await res.json();
                if (data.success) {
                    window.location.href = `/payment?pnr=${data.pnr}&amount=${passengers.length * baseFare}`;
                } else { 
                    alert(data.message); 
                    btn.disabled = false; 
                    btn.innerHTML = originalText; 
                }
            } catch (err) { 
                console.error(err); 
                btn.disabled = false; 
                btn.innerHTML = originalText; 
                alert("Connection failed");
            }
        });
    }
});