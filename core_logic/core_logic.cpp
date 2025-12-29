#include "core_logic.h"
#include <iostream>
#include <vector>
#include <string>
#include <cstring>
#include <unordered_set>
#include <map>
#include <queue>
#include <limits>
#include <sstream>

// --- Helper: Get Berth Type ---
std::string get_berth_type(int seat_num) {
    int mod = seat_num % 8;
    if (mod == 1 || mod == 4) return "LOWER";
    if (mod == 2 || mod == 5) return "MIDDLE";
    if (mod == 3 || mod == 6) return "UPPER";
    if (mod == 7) return "SIDE_LOWER";
    if (mod == 0) return "SIDE_UPPER";
    return "UNKNOWN";
}

// --- Helper: Find any available seat number ---
int find_available(int total_seats, std::unordered_set<int>& occupied_set) {
    for (int i = 1; i <= total_seats; ++i) {
        if (occupied_set.find(i) == occupied_set.end()) {
            return i;
        }
    }
    return -1; // None found
}

// --- PROJECT 3: CNF / RAC / WL BATCH FINDER ---
extern "C" __declspec(dllexport) void find_seats_batch(
    int total_berths, int total_rac_seats,
    int* occupied_berths, int occupied_berth_count,
    int* occupied_rac, int occupied_rac_count,
    int current_wl_count,
    int num_passengers,
    const char** preferences, 
    BookingResult* results_array
) {
    // 1. Load currently booked seats into fast sets
    std::unordered_set<int> booked_berths;
    for(int i = 0; i < occupied_berth_count; ++i) {
        booked_berths.insert(occupied_berths[i]);
    }
    std::unordered_set<int> booked_rac;
    for(int i = 0; i < occupied_rac_count; ++i) {
        booked_rac.insert(occupied_rac[i]);
    }

    int wl_counter = current_wl_count;

    // 2. Process each passenger request one by one
    for(int p = 0; p < num_passengers; ++p) {
        std::string pref(preferences[p]);
        int found_seat_num = -1;
        std::string berth_type = "UNKNOWN";
        std::string status = "WL";

        // --- A. TRY TO FIND CONFIRMED (CNF) BERTH ---
        
        // A1. Try for preferred berth
        if (pref != "ANY") {
            for (int i = 1; i <= total_berths; ++i) {
                if (booked_berths.find(i) == booked_berths.end()) {
                    std::string b_type = get_berth_type(i);
                    bool match = (pref == "LOWER" && (b_type == "LOWER" || b_type == "SIDE_LOWER")) ||
                                 (pref == "UPPER" && (b_type == "UPPER" || b_type == "SIDE_UPPER")) ||
                                 (pref == "MIDDLE" && b_type == "MIDDLE");
                    if (match) {
                        found_seat_num = i;
                        berth_type = b_type;
                        break;
                    }
                }
            }
        }
        
        // A2. If no preference match, find ANY available berth
        if (found_seat_num == -1) {
            int any_berth = find_available(total_berths, booked_berths);
            if (any_berth != -1) {
                found_seat_num = any_berth;
                berth_type = get_berth_type(any_berth);
            }
        }

        // If we found a berth, set status to CNF
        if (found_seat_num != -1) {
            status = "CNF";
            booked_berths.insert(found_seat_num); // Reserve it for this batch
        } 
        else {
            // --- B. NO CNF. TRY TO FIND RAC SEAT ---
            int any_rac = find_available(total_rac_seats, booked_rac);
            if (any_rac != -1) {
                found_seat_num = any_rac; // This is the RAC number (e.g., 1-16)
                status = "RAC";
                berth_type = "RAC"; // RAC is a seat, not a berth
                booked_rac.insert(found_seat_num); // Reserve it
            }
        }
        
        // 3. WRITE RESULT for this passenger
        BookingResult& res = results_array[p];
        res.seat_id = -1; // We only know the seat *number*, Python will find the ID
        
        if (status == "CNF") {
            strncpy(res.status, "CNF", 5);
            snprintf(res.seat_number, 10, "%d", found_seat_num);
            strncpy(res.berth_type, berth_type.c_str(), 15);
        }
        else if (status == "RAC") {
            strncpy(res.status, "RAC", 5);
            snprintf(res.seat_number, 10, "R%d", found_seat_num); // e.g., R1, R2
            strncpy(res.berth_type, "RAC", 15);
        }
        else {
            // --- C. NO CNF or RAC. ASSIGN WAITLIST (WL) ---
            wl_counter++;
            strncpy(res.status, "WL", 5);
            snprintf(res.seat_number, 10, "WL%d", wl_counter);
            strncpy(res.berth_type, "WL", 15);
        }
    }
}

// --- GRAPH/PATHFINDING LOGIC (UNCHANGED) ---
// (Static variables and functions: Edge, adj, path_result_str, clear_graph, build_graph_with_time, find_fastest_path)
static std::string path_result_str;
struct Edge { std::string to_station; int departure_time; int arrival_time; int travel_time; };
static std::map<std::string, std::vector<Edge>> adj;
using PII = std::pair<int, std::string>;
struct CompareDist { bool operator()(const PII& a, const PII& b) { return a.first > b.first; } };

extern "C" __declspec(dllexport) void clear_graph() { adj.clear(); }

extern "C" __declspec(dllexport) void build_graph_with_time(const char* a, const char* b, int dep_m, int arr_m) {
    std::string from(a), to(b);
    int duration = arr_m - dep_m;
    if (duration < 0) duration += 1440; // Next day
    adj[from].push_back({to, dep_m, arr_m, duration});
}

extern "C" __declspec(dllexport) const char* find_fastest_path(const char* from_s, const char* to_s) {
    std::string start(from_s), end(to_s);
    std::priority_queue<PII, std::vector<PII>, CompareDist> pq;
    std::map<std::string, int> dist;
    std::map<std::string, std::string> prev;
    std::map<std::string, int> arrival_at_node;
    std::unordered_set<std::string> stations;
    for (auto const& [st, edges] : adj) {
        stations.insert(st);
        for(auto const& e : edges) stations.insert(e.to_station);
    }
    for (const auto& st : stations) dist[st] = std::numeric_limits<int>::max();

    if (dist.find(start) == dist.end()) {
        path_result_str = "Error: Starting station '" + start + "' not found.";
        return path_result_str.c_str();
    }
    dist[start] = 0;
    arrival_at_node[start] = 0;
    pq.push({0, start});

    while (!pq.empty()) {
        int d = pq.top().first;
        std::string u = pq.top().second;
        pq.pop();
        if (d > dist[u]) continue;
        if (u == end) break;
        int u_arrival = arrival_at_node[u];
        if (adj.find(u) == adj.end()) continue;
        for (auto const& edge : adj[u]) {
            std::string v = edge.to_station;
            int wait_time = 0;
            if (u != start) {
                wait_time = edge.departure_time - u_arrival;
                if (wait_time < 0) wait_time += 1440; // Next day
            }
            int total_time = dist[u] + edge.travel_time + wait_time;
            if (total_time < dist[v]) {
                dist[v] = total_time;
                prev[v] = u;
                arrival_at_node[v] = edge.arrival_time;
                pq.push({total_time, v});
            }
        }
    }
    if (dist.find(end) == dist.end() || dist[end] == std::numeric_limits<int>::max()) {
        path_result_str = "No path found from " + start + " to " + end + ".";
    } else {
        std::string path = "";
        std::string curr = end;
        while (curr != start) {
            path = " -> " + curr + path;
            if (prev.find(curr) == prev.end()) { path = "Error" + path; break; }
            curr = prev[curr];
        }
        path = start + path;
        std::stringstream ss;
        ss << "Fastest Path: " << path << " (Total: " << (dist[end] / 60) << "h " << (dist[end] % 60) << "m)";
        path_result_str = ss.str();
    }
    return path_result_str.c_str();
}