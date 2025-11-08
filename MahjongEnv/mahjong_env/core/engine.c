// mahjong_env/core/engine.c
// C 层核心实现：支持副露、常见番型判定、基础计分与 JSON 快照导出
#include "engine.h"
#include <stdlib.h>
#include <string.h>
#include <stdio.h>

// ---------- 内部助手 ----------

// 判断是否为花色牌（万/条/筒，index 0..26）
static inline int tile_is_suit(int t) {
    return (t >= 0 && t < 27);
}

// 获取牌在花色内的位置 0..8
static inline int tile_pos_in_suit(int t) {
    return t % 9;
}

// xorshift 随机数用于 shuffle
static void xorshift32(uint32_t* seed) {
    uint32_t x = *seed;
    if (x == 0) x = 0xDEADBEEF;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *seed = x;
}

static void shuffle_array(uint8_t* a, int n, uint32_t* seedp) {
    uint32_t seed = *seedp;
    if (seed == 0) seed = 0xDEADBEEF;
    for (int i = n - 1; i > 0; --i) {
        // RNG advance
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        uint32_t r = seed % (i + 1);
        uint8_t tmp = a[i]; a[i] = a[r]; a[r] = tmp;
    }
    *seedp = seed;
}

// ---------- GameState 初始化与发牌 ----------

void engine_init_state(GameState* s) {
    memset(s, 0, sizeof(GameState));
    s->wall_index = 0;
    s->last_discard_tile = -1;
    s->last_discard_player = -1;
    s->dealer = 0;
    s->current_player = s->dealer;
}

void engine_shuffle_and_deal(GameState* s, uint32_t seed) {
    // 构建墙并洗牌
    uint8_t wall[TOTAL_TILES];
    int idx = 0;
    for (int t = 0; t < TILE_TYPES; ++t) {
        for (int c = 0; c < COPIES; ++c) {
            wall[idx++] = (uint8_t)t;
        }
    }
    shuffle_array(wall, TOTAL_TILES, &seed);
    memcpy(s->wall, wall, TOTAL_TILES);
    s->wall_index = 0;

    // 清空手牌/弃牌/副露
    for (int p=0;p<PLAYERS;++p) {
        memset(s->hands[p].counts, 0, TILE_TYPES);
        s->discard_counts[p] = 0;
        s->meld_counts[p] = 0;
    }
    s->last_discard_tile = -1;
    s->last_discard_player = -1;

    // 发牌：每人 12 张（3 轮 x 4），再每人补 1 张，庄家再补 1 张
    for (int round=0; round<3; ++round) {
        for (int p=0;p<PLAYERS;++p) {
            for (int k=0;k<4;++k) {
                int t = s->wall[s->wall_index++];
                s->hands[p].counts[t]++;
            }
        }
    }
    // 每人再补 1 张
    for (int p=0;p<PLAYERS;++p) {
        int t = s->wall[s->wall_index++];
        s->hands[p].counts[t]++;
    }
    // 庄家再补 1 张
    int t = s->wall[s->wall_index++];
    s->hands[s->dealer].counts[t]++;
    s->current_player = s->dealer;
}

// ---------- 摸牌/出牌 ----------

int engine_draw(GameState* s, int player) {
    if (s->wall_index >= TOTAL_TILES) return -1;
    int t = s->wall[s->wall_index++];
    s->hands[player].counts[t]++;
    return t;
}

int engine_discard(GameState* s, int player, int tile) {
    if (tile < 0 || tile >= TILE_TYPES) return -1;
    if (s->hands[player].counts[tile] == 0) return -2; // 无此牌
    s->hands[player].counts[tile]--;
    int dc = s->discard_counts[player];
    s->discards[player][dc] = (uint8_t)tile;
    s->discard_counts[player]++;
    s->last_discard_tile = tile;
    s->last_discard_player = player;
    s->current_player = (player + 1) % PLAYERS;
    return 0;
}

// ---------- 副露（吃/碰/杠）实现 ----------

// helper: 添加 meld 到 player
static int add_meld(GameState* s, int player, int mtype, uint8_t* tiles, int tiles_count, int from_player) {
    if (player < 0 || player >= PLAYERS) return -1;
    int mc = s->meld_counts[player];
    if (mc >= MAX_MELDS_PER_PLAYER) return -2;
    Meld* m = &s->melds[player][mc];
    m->type = (uint8_t)mtype;
    m->tiles_count = (uint8_t)tiles_count;
    for (int i=0;i<tiles_count && i<4;++i) m->tiles[i] = tiles[i];
    m->from_player = (int8_t)from_player;
    s->meld_counts[player] += 1;
    return 0;
}

// engine_claim_pong: 玩家对上家或任意最后弃牌碰
int engine_claim_pong(GameState* s, int player) {
    int tile = s->last_discard_tile;
    if (tile < 0) return -1;
    if (s->hands[player].counts[tile] < 2) return -2; // 手牌不足两张
    // 从手里移除两张并记录副露
    s->hands[player].counts[tile] -= 2;
    uint8_t tiles[4];
    tiles[0] = (uint8_t)tile;
    tiles[1] = (uint8_t)tile;
    tiles[2] = (uint8_t)tile;
    if (add_meld(s, player, MELD_PONG, tiles, 3, s->last_discard_player) != 0) return -3;
    // 将最后弃牌从其玩家弃牌记录中保留（不删除历史），但逻辑上该牌被吃碰者取得
    s->current_player = player; // 获得出牌权
    return 0;
}

// engine_claim_chow: 仅允许下家吃（此处不做下家判定，调用者需保证规则）
// start_tile: sequence 的起始牌索引（例如吃 4-5-6 则传 4）
int engine_claim_chow(GameState* s, int player, int start_tile) {
    int tile = s->last_discard_tile;
    if (tile < 0) return -1;

    // 验证顺子范围
    if (start_tile < 0 || start_tile + 2 >= 27) return -3;

    // 检查顺子是否包含弃牌
    int contains_discard = 0;
    for (int i = 0; i < 3; i++) {
        if (start_tile + i == tile) {
            contains_discard = 1;
            break;
        }
    }
    if (!contains_discard) return -2;

    // 检查手牌是否包含其他两张牌
    for (int i = 0; i < 3; i++) {
        int current_tile = start_tile + i;
        if (current_tile == tile) continue; // 跳过弃牌

        if (s->hands[player].counts[current_tile] == 0) {
            return -4; // 缺少所需牌
        }
    }

    // 从手牌中移除两张牌
    for (int i = 0; i < 3; i++) {
        int current_tile = start_tile + i;
        if (current_tile == tile) continue; // 跳过弃牌
        s->hands[player].counts[current_tile]--;
    }

    // 创建副露
    uint8_t tiles[3] = {(uint8_t)start_tile, (uint8_t)(start_tile+1), (uint8_t)(start_tile+2)};
    if (add_meld(s, player, MELD_CHOW, tiles, 3, s->last_discard_player) != 0) {
        // 如果添加失败，恢复手牌
        for (int i = 0; i < 3; i++) {
            int current_tile = start_tile + i;
            if (current_tile == tile) continue;
            s->hands[player].counts[current_tile]++;
        }
        return -5;
    }

    s->current_player = player;
    return 0;
}

// engine_claim_kong: kong_type 0 明杠（用别人弃牌凑4），1 暗杠（手中4张），2 加杠（已有碰，补第4张）
int engine_claim_kong(GameState* s, int player, int kong_type, int tile) {
    if (kong_type == 0) {
        // 明杠：最后弃牌为 tile，手中需有三张
        if (tile != s->last_discard_tile) return -1;
        if (s->hands[player].counts[tile] < 3) return -2;
        // 移除三张
        s->hands[player].counts[tile] -= 3;
        uint8_t tiles[4] = {(uint8_t)tile,(uint8_t)tile,(uint8_t)tile,(uint8_t)tile};
        if (add_meld(s, player, MELD_KONG, tiles, 4, s->last_discard_player) != 0) return -3;
        s->current_player = player;
        return 0;
    } else if (kong_type == 1) {
        // 暗杠：手中有 4 张同牌
        if (s->hands[player].counts[tile] < 4) return -2;
        s->hands[player].counts[tile] -= 4;
        uint8_t tiles[4] = {(uint8_t)tile,(uint8_t)tile,(uint8_t)tile,(uint8_t)tile};
        if (add_meld(s, player, MELD_KONG, tiles, 4, -1) != 0) return -3;
        // 摸牌权通常不变，但这里将当前玩家设为 player 以便其继续动作
        s->current_player = player;
        return 0;
    } else if (kong_type == 2) {
        // 加杠：必须已有碰并手中多出另一张 tile
        int found = -1;
        for (int i=0;i<s->meld_counts[player];++i) {
            Meld* m = &s->melds[player][i];
            if (m->type == MELD_PONG && m->tiles_count >= 1 && m->tiles[0] == (uint8_t)tile) {
                found = i; break;
            }
        }
        if (found == -1) return -1;
        if (s->hands[player].counts[tile] < 1) return -2;
        // 从手中移除一张并把对应 meld 从 pong 升级为 kong
        s->hands[player].counts[tile]--;
        Meld* m = &s->melds[player][found];
        m->type = MELD_KONG;
        m->tiles[3] = (uint8_t)tile;
        m->tiles_count = 4;
        s->current_player = player;
        return 0;
    }
    return -9;
}

// ---------- 胡牌判定与番型检测 ----------

// 递归检查是否可被拆成若干面子（用于平胡判定的子过程）
static bool can_form_melds(uint8_t counts[TILE_TYPES]) {
    int t;
    for (t = 0; t < TILE_TYPES; ++t) {
        if (counts[t] != 0) break;
    }
    if (t == TILE_TYPES) return true; // 全部为零 -> 成功

    // 尝试刻子
    if (counts[t] >= 3) {
        counts[t] -= 3;
        if (can_form_melds(counts)) { counts[t] += 3; return true; }
        counts[t] += 3;
    }

    // 尝试顺子（仅花色牌）
    if (t < 27) {
        int pos = t % 9;
        if (pos <= 6 && counts[t+1] > 0 && counts[t+2] > 0) {
            counts[t]--; counts[t+1]--; counts[t+2]--;
            if (can_form_melds(counts)) { counts[t]++; counts[t+1]++; counts[t+2]++; return true; }
            counts[t]++; counts[t+1]++; counts[t+2]++;
        }
    }
    return false;
}

bool engine_can_win(const HandCounts* hand_in, int incoming_tile) {
    uint8_t counts[TILE_TYPES];
    memcpy(counts, hand_in->counts, TILE_TYPES);
    if (incoming_tile >= 0 && incoming_tile < TILE_TYPES) counts[incoming_tile]++;

    // 总数应为 14（mod 3 == 2）
    int total = 0;
    for (int i=0;i<TILE_TYPES;++i) total += counts[i];
    if (total % 3 != 2) return false;

    // 七对特殊判断（手上 14 张且为七对）
    int pairs = 0;
    int singles = 0;
    for (int i=0;i<TILE_TYPES;++i) {
        if (counts[i] == 1) singles++;
        else if (counts[i] == 2) pairs++;
        else if (counts[i] == 3) singles += 3;
        else if (counts[i] == 4) pairs += 2;
    }
    if (total == 14) {
        // 七对：7 个对子（不考虑龙七对等变体）
        int pair_count = 0;
        for (int i=0;i<TILE_TYPES;++i) {
            if (counts[i] == 2) pair_count++;
            else if (counts[i] == 4) pair_count += 2;
        }
        if (pair_count == 7) return true;
    }

    // 标准和牌：找将（对子），再检查剩余是否可组成面子
    for (int t=0;t<TILE_TYPES;++t) {
        if (counts[t] >= 2) {
            counts[t] -= 2;
            if (can_form_melds(counts)) { counts[t] += 2; return true; }
            counts[t] += 2;
        }
    }
    return false;
}

// 七对检测（单独暴露）
int engine_is_seven_pairs(const HandCounts* hand) {
    int total = 0;
    int pair_count = 0;

    for (int i = 0; i < TILE_TYPES; i++) {
        total += hand->counts[i];
        if (hand->counts[i] == 2) {
            pair_count++;
        } else if (hand->counts[i] != 0) {
            // 如果有1、3、4张的情况，不是标准七对
            return 0;
        }
    }

    return (total == 14 && pair_count == 7) ? 1 : 0;
}

// 碰碰和（所有面子皆为刻子/杠），这里基于 counts+incoming_tile 判断（简化实现）
int engine_is_all_pungs(const HandCounts* hand, int incoming_tile) {
    uint8_t counts[TILE_TYPES];
    memcpy(counts, hand->counts, TILE_TYPES);
    if (incoming_tile >= 0) counts[incoming_tile]++;

    int total = 0;
    for (int i = 0; i < TILE_TYPES; i++) total += counts[i];
    if (total % 3 != 2) return 0;

    // 找将牌
    for (int t = 0; t < TILE_TYPES; t++) {
        if (counts[t] >= 2) {
            counts[t] -= 2;

            // 检查剩余是否全部为刻子（3张）或杠（4张）
            int ok = 1;
            for (int i = 0; i < TILE_TYPES; i++) {
                if (counts[i] != 0 && counts[i] != 3 && counts[i] != 4) {
                    ok = 0;
                    break;
                }
            }
            counts[t] += 2;
            if (ok) return 1;
        }
    }
    return 0;
}

// 清一色（只包含同一花色的数字牌，可包含字牌视规则不同；此处实现：只含一款数字花色或仅字牌视为非清一色）
int engine_is_flush(const HandCounts* hand, int incoming_tile) {
    uint8_t counts[TILE_TYPES];
    memcpy(counts, hand->counts, TILE_TYPES);
    if (incoming_tile >= 0) counts[incoming_tile]++;

    int suits_present[3] = {0, 0, 0}; // 万(0-8), 条(9-17), 筒(18-26)
    int has_honors = 0;

    // 检查数字牌
    for (int i = 0; i < 27; i++) {
        if (counts[i] > 0) {
            suits_present[i / 9] = 1;
        }
    }

    // 检查字牌
    for (int i = 27; i < TILE_TYPES; i++) {
        if (counts[i] > 0) {
            has_honors = 1;
            break;
        }
    }

    // 清一色：只有一种花色且没有字牌
    int suit_count = suits_present[0] + suits_present[1] + suits_present[2];
    return (suit_count == 1 && !has_honors) ? 1 : 0;
}

// ---------- 基础计分（示例） ----------
// 返回基础番数（非最终点数），此函数为示例，可按区域规则扩展
int engine_score_basic(const GameState* s, int winner, int winning_tile) {
    // 简单计分示例：
    // 平胡：1\n
    // 自摸 +1\n
    // 碰碰和 +2\n
    // 清一色 +4\n
    // 七对 +4\n
    // （这些数字仅作示例）
    int fan = 0;
    // 检查手牌（取 winner 的 hand）
    HandCounts hc;
    memcpy(&hc, &s->hands[winner], sizeof(HandCounts));
    // 若 last_discard_player != -1 且 等于其他玩家表示点炮，否则视为自摸（假设调用者先设置 last_discard）
    int winning_from_discard = (s->last_discard_player != -1 && s->last_discard_player != winner);
    if (!winning_from_discard) {
        fan += 1; // 自摸 bonus
    }
    // seven pairs
    if (engine_is_seven_pairs(&hc)) fan += 4;
    if (engine_is_all_pungs(&hc, winning_tile)) fan += 2;
    if (engine_is_flush(&hc, winning_tile)) fan += 4;
    // 若为普通平胡且其他无番，至少给 1
    if (fan == 0) fan = 1;
    return fan;
}

// ---------- JSON 导出（用于 Python 层导出日志） ----------
// 将状态序列化为 JSON 写入 out（最多 maxlen-1 字节），返回写入长度或 -1
int engine_serialize_state_json(const GameState* s, char* out, int maxlen) {
    if (!s || !out || maxlen <= 0) return -1;
    // 使用 snprintf 构造一个基本 JSON（无需高性能 JSON 库，此处足够用于导出）
    // 注意：为了简洁实现，采用较为紧凑的格式；若需严格 JSON，请在 Python 层使用 snapshot 并 json.dumps
    int used = 0;
    int n;
    n = snprintf(out + used, maxlen - used,
                 "{\"current_player\":%d,\"dealer\":%d,\"wall_remaining\":%d,",
                 s->current_player, s->dealer, TOTAL_TILES - s->wall_index);
    if (n < 0) return -1; used += n; if (used >= maxlen) return -1;

    // hands
    n = snprintf(out + used, maxlen - used, "\"hands\":[");
    if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
    for (int p=0;p<PLAYERS;++p) {
        n = snprintf(out + used, maxlen - used, "[");
        if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
        for (int i=0;i<TILE_TYPES;++i) {
            n = snprintf(out + used, maxlen - used, "%d%s", s->hands[p].counts[i], (i==TILE_TYPES-1)?"":",");
            if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
        }
        n = snprintf(out + used, maxlen - used, "]%s", (p==PLAYERS-1)?"":",");
        if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
    }
    n = snprintf(out + used, maxlen - used, "],");
    if (n < 0) return -1; used += n; if (used >= maxlen) return -1;

    // discards
    n = snprintf(out + used, maxlen - used, "\"discards\":[");
    if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
    for (int p=0;p<PLAYERS;++p) {
        n = snprintf(out + used, maxlen - used, "[");
        if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
        for (int i=0;i<s->discard_counts[p];++i) {
            n = snprintf(out + used, maxlen - used, "%d%s", s->discards[p][i], (i==s->discard_counts[p]-1)?"":",");
            if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
        }
        n = snprintf(out + used, maxlen - used, "]%s", (p==PLAYERS-1)?"":",");
        if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
    }
    n = snprintf(out + used, maxlen - used, "],");
    if (n < 0) return -1; used += n; if (used >= maxlen) return -1;

    // melds (简要)
    n = snprintf(out + used, maxlen - used, "\"melds\":[");
    if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
    for (int p=0;p<PLAYERS;++p) {
        n = snprintf(out + used, maxlen - used, "[");
        if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
        for (int m=0;m<s->meld_counts[p];++m) {
            Meld* md = &s->melds[p][m];
            n = snprintf(out + used, maxlen - used, "{\"type\":%d,\"from\":%d,\"tiles\":[", md->type, md->from_player);
            if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
            for (int i=0;i<md->tiles_count;++i) {
                n = snprintf(out + used, maxlen - used, "%d%s", md->tiles[i], (i==md->tiles_count-1)?"":",");
                if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
            }
            n = snprintf(out + used, maxlen - used, "]}%s", (m==s->meld_counts[p]-1)?"":",");
            if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
        }
        n = snprintf(out + used, maxlen - used, "]%s", (p==PLAYERS-1)?"":",");
        if (n < 0) return -1; used += n; if (used >= maxlen) return -1;
    }
    n = snprintf(out + used, maxlen - used, "],");
    if (n < 0) return -1; used += n; if (used >= maxlen) return -1;

    n = snprintf(out + used, maxlen - used, "\"last_discard_tile\":%d,\"last_discard_player\":%d}", s->last_discard_tile, s->last_discard_player);
    if (n < 0) return -1; used += n; if (used >= maxlen) return -1;

    return used;
}
