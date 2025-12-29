#ifndef CORE_LOGIC_H
#define CORE_LOGIC_H

// The result for a single passenger
struct BookingResult {
    int seat_id;          // The DB seat_id (or -1)
    char status[5];       // CNF, RAC, WL
    char seat_number[10]; // e.g., "32", "R1", "WL1"
    char berth_type[15];  // LOWER, MIDDLE, RAC, WL
};

#ifdef __cplusplus
extern "C" {
#endif

    // --- UPGRADED BATCH FINDER (WITH RAC) ---
    __declspec(dllexport) void find_seats_batch(
        // --- Coach Capacity ---
        int total_berths,      // e.g., 72
        int total_rac_seats,   // e.g., 16
        // --- Current Bookings ---
        int* occupied_berths,   // List of CNF seat numbers (1-72)
        int occupied_berth_count,
        int* occupied_rac,      // List of RAC seat numbers (1-16)
        int occupied_rac_count,
        int current_wl_count,
        // --- Passenger Request ---
        int num_passengers,
        const char** preferences, // Array of preference strings
        BookingResult* results_array // Output array
    );

    // --- GRAPH/PATHFINDING LOGIC (Unchanged) ---
    __declspec(dllexport) void clear_graph();

    __declspec(dllexport) void build_graph_with_time(
        const char* station_a, 
        const char* station_b, 
        int departure_minutes, 
        int arrival_minutes
    );

    __declspec(dllexport) const char* find_fastest_path(
        const char* from_station, 
        const char* to_station
    );

#ifdef __cplusplus
}
#endif
#endif // CORE_LOGIC_H