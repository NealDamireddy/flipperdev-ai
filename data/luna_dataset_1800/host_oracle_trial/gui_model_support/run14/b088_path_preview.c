#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct FuriMessageQueue FuriMessageQueue;
typedef struct FuriMutex FuriMutex;
typedef enum {
    InputKeyUp,
    InputKeyDown,
    InputKeyRight,
    InputKeyLeft,
    InputKeyOk,
    InputKeyBack,
    InputKeyMAX, /**< Special value */
} InputKey;
typedef enum {
    InputTypePress, /**< Press event, emitted after debounce */
    InputTypeRelease, /**< Release event, emitted after debounce */
    InputTypeShort, /**< Short event, emitted after InputTypeRelease done within INPUT_LONG_PRESS interval */
    InputTypeLong, /**< Long event, emitted after INPUT_LONG_PRESS_COUNTS interval, asynchronous to InputTypeRelease  */
    InputTypeRepeat, /**< Repeat event, emitted with INPUT_LONG_PRESS_COUNTS period after InputTypeLong event */
    InputTypeMAX, /**< Special value for exceptional */
} InputType;
typedef struct {
    union {
        uint32_t sequence;
        struct {
            uint8_t sequence_source   : 2;
            uint32_t sequence_counter : 30;
        };
    };
    InputKey key;
    InputType type;
} InputEvent;
typedef struct {
    uint8_t value;
} AsciiEvent;
#define MAP_WIDTH 10U
#define MAP_HEIGHT 8U
#define CELL_COUNT (MAP_WIDTH * MAP_HEIGHT)
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint8_t goal_x;
    uint8_t goal_y;
    uint16_t route_rows[MAP_HEIGHT];
    uint8_t distance;
    bool route_valid;
} PathApp;
static const uint16_t walls[MAP_HEIGHT] = {
    0x0000U, 0x0020U, 0x0020U, 0x00E0U, 0x0080U, 0x0000U, 0x001CU, 0x0010U,
};
static bool is_wall(uint8_t x, uint8_t y) {
    return (walls[y] & (uint16_t)(1U << x)) != 0U;
}
static bool shortest_path(uint8_t goal_x, uint8_t goal_y, uint16_t* route, uint8_t* distance) {
    int16_t parent[CELL_COUNT];
    uint8_t levels[CELL_COUNT];
    uint8_t queue[CELL_COUNT];
    for(uint8_t i = 0U; i < CELL_COUNT; i++) {
        parent[i] = -1;
        levels[i] = 0U;
    }
    memset(route, 0, MAP_HEIGHT * sizeof(*route));
    if(is_wall(0U, 0U) || is_wall(goal_x, goal_y)) return false;

    uint8_t start = 0U;
    uint8_t goal = (uint8_t)(goal_y * MAP_WIDTH + goal_x);
    uint8_t head = 0U;
    uint8_t tail = 0U;
    queue[tail++] = start;
    parent[start] = start;
    while(head < tail && parent[goal] < 0) {
        uint8_t current = queue[head++];
        uint8_t x = (uint8_t)(current % MAP_WIDTH);
        uint8_t y = (uint8_t)(current / MAP_WIDTH);
        uint8_t nx[4] = {x, x, x, x};
        uint8_t ny[4] = {y, y, y, y};
        bool valid[4] = {false, false, false, false};
        if(y > 0U) { ny[0] = (uint8_t)(y - 1U); valid[0] = true; }
        if(y + 1U < MAP_HEIGHT) { ny[1] = (uint8_t)(y + 1U); valid[1] = true; }
        if(x > 0U) { nx[2] = (uint8_t)(x - 1U); valid[2] = true; }
        if(x + 1U < MAP_WIDTH) { nx[3] = (uint8_t)(x + 1U); valid[3] = true; }
        for(uint8_t d = 0U; d < 4U; d++) {
            if(!valid[d] || is_wall(nx[d], ny[d])) continue;
            uint8_t next = (uint8_t)(ny[d] * MAP_WIDTH + nx[d]);
            if(parent[next] >= 0) continue;
            parent[next] = current;
            levels[next] = (uint8_t)(levels[current] + 1U);
            queue[tail++] = next;
        }
    }
    if(parent[goal] < 0) return false;
    *distance = levels[goal];
    uint8_t current = goal;
    while(true) {
        uint8_t x = (uint8_t)(current % MAP_WIDTH);
        uint8_t y = (uint8_t)(current / MAP_WIDTH);
        route[y] |= (uint16_t)(1U << x);
        if(current == start) break;
        current = (uint8_t)parent[current];
    }
    return true;
}
static void process_input(PathApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyUp:
        if(app->goal_y > 0U) app->goal_y--;
        app->route_valid = false;
        memset(app->route_rows, 0, sizeof(app->route_rows));
        break;
    case InputKeyDown:
        if(app->goal_y + 1U < MAP_HEIGHT) app->goal_y++;
        app->route_valid = false;
        memset(app->route_rows, 0, sizeof(app->route_rows));
        break;
    case InputKeyLeft:
        if(app->goal_x > 0U) app->goal_x--;
        app->route_valid = false;
        memset(app->route_rows, 0, sizeof(app->route_rows));
        break;
    case InputKeyRight:
        if(app->goal_x + 1U < MAP_WIDTH) app->goal_x++;
        app->route_valid = false;
        memset(app->route_rows, 0, sizeof(app->route_rows));
        break;
    case InputKeyOk:
        app->route_valid = shortest_path(app->goal_x, app->goal_y, app->route_rows, &app->distance);
        break;
    case InputKeyBack:
        memset(app->route_rows, 0, sizeof(app->route_rows));
        app->route_valid = false;
        break;
    default: break;
    }
}

int main(void) {
 PathApp a={.goal_x=9U,.goal_y=7U}; uint8_t d=0U; uint16_t route[MAP_HEIGHT];
 assert(shortest_path(9U,7U,route,&d) && d==16U);
 assert((route[0]&1U)!=0U && (route[7]&(1U<<9))!=0U);
 assert(!shortest_path(5U,1U,route,&d));
 bool running=true; InputEvent right={.key=InputKeyRight,.type=InputTypeShort}; process_input(&a,&right,&running);
 assert(a.goal_x==9U && !a.route_valid);
 InputEvent ok={.key=InputKeyOk,.type=InputTypeShort}; process_input(&a,&ok,&running);
 assert(a.route_valid && a.distance==16U);
 return 0;
}
