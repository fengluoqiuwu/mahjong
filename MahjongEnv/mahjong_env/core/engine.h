// mahjong_env/core/engine.h
// C 层核心头文件（升级版）
// 功能：
//   - 游戏状态存储（墙牌、玩家手牌、弃牌、副露、当前玩家等）
//   - 核心操作 API（摸牌、出牌、碰/吃/杠、胡牌判定）
//   - 番型判定（七对、碰碰胡、清一色）
//   - 状态导出（JSON 快照）
//   - 为 Python/Cython 等上层提供调用接口

#ifndef MAHJONG_ENGINE_H
#define MAHJONG_ENGINE_H

#include <stdint.h>
#include <stdbool.h>

// -------------------- 常量定义 --------------------

// 麻将牌总类型（万/条/筒 0~26，风牌 东南西北 27~30，箭牌 中发白 31~33）
#define TILE_TYPES 34
// 每种牌的份数
#define COPIES 4
// 标准麻将总牌数 (34 * 4 = 136 张)
#define TOTAL_TILES (TILE_TYPES * COPIES)
// 玩家数量
#define PLAYERS 4

// 玩家最多副露数（可根据需求调整）
#define MAX_MELDS_PER_PLAYER 4

// 副露类型常量定义
#define MELD_CHOW 0   // 吃（顺子）
#define MELD_PONG 1   // 碰（刻子）
#define MELD_KONG 2   // 杠（明杠/暗杠/加杠）

// -------------------- 数据结构 --------------------

/**
 * @brief 玩家手牌计数结构
 * * 使用定长数组存储每种麻将牌（0-33）在玩家手中的数量（0-4）。
 */
typedef struct {
    uint8_t counts[TILE_TYPES]; // 每种牌的数量（0~4）
} HandCounts;

/**
 * @brief 副露（meld）结构
 * * 用于记录玩家通过吃/碰/杠形成的牌组。
 */
typedef struct {
    uint8_t type;           // MELD_CHOW / MELD_PONG / MELD_KONG
    uint8_t tiles[4];       // 副露中的牌（吃=3, 碰=3, 杠=4）
    uint8_t tiles_count;    // 实际包含牌数
    int8_t from_player;     // 来源玩家编号（-1 表示自己摸/暗杠，0..3 表示其他玩家弃牌）
} Meld;

/**
 * @brief 游戏核心状态结构体
 * * 存储当前局游戏的所有关键信息。
 */
typedef struct {
    uint8_t wall[TOTAL_TILES];          // 打乱后的牌墙序列（牌值 0..33）
    int wall_index;                      // 下一张要摸的牌在墙上的索引

    HandCounts hands[PLAYERS];          // 每位玩家的手牌计数

    uint8_t discards[PLAYERS][TOTAL_TILES]; // 每位玩家弃牌序列（按顺序记录，牌值 0..33）
    int discard_counts[PLAYERS];            // 每位玩家弃牌数量

    Meld melds[PLAYERS][MAX_MELDS_PER_PLAYER]; // 每位玩家的副露列表
    int meld_counts[PLAYERS];                  // 每位玩家副露数量

    int current_player;                // 当前行动玩家编号（0..3）
    int dealer;                        // 庄家玩家编号

    int last_discard_tile;             // 最近被打出的牌值（-1 表示无）
    int last_discard_player;           // 最近打牌玩家编号（-1 表示无）
} GameState;

// -------------------- API 函数 --------------------

/**
 * @brief 初始化游戏状态。
 * * 清空所有玩家手牌、副露、弃牌记录，并重置墙牌索引和最近弃牌信息。
 * * @param s 指向要初始化的 GameState 结构体。
 */
void engine_init_state(GameState* s);

/**
 * @brief 洗牌并发牌。
 * * 构建并打乱牌墙，然后按规则发牌：庄家14张，其他玩家13张。
 * 设置庄家和当前行动玩家。
 * * @param s 指向 GameState 结构体。
 * @param seed 用于随机数生成器的种子。
 */
void engine_shuffle_and_deal(GameState* s, uint32_t seed);

/**
 * @brief 摸牌。
 * * 从牌墙顶（wall_index）摸一张牌并加入指定玩家手牌。
 * * @param s 指向 GameState 结构体。
 * @param player 摸牌的玩家编号 (0..3)。
 * @return 摸到的牌的索引 0~33，若牌墙空返回 -1。
 */
int engine_draw(GameState* s, int player);

/**
 * @brief 出牌。
 * * 玩家打出手牌中的一张牌，将其加入弃牌堆，并更新最近弃牌记录。
 * 将控制权转移给下一位玩家。
 * * @param s 指向 GameState 结构体。
 * @param player 出牌的玩家编号 (0..3)。
 * @param tile 打出的牌值 (0..33)。
 * @return 0 表示成功，-1 表示牌值非法，-2 表示手上没有该牌。
 */
int engine_discard(GameState* s, int player, int tile);

/**
 * @brief 申明碰牌（Pong）。
 * * 玩家对最近被打出的牌 last_discard_tile 碰牌。
 * 成功后从手牌中移除两张相同的牌，添加副露，并将出牌权交给自己。
 * * @param s 指向 GameState 结构体。
 * @param player 碰牌的玩家编号 (0..3)。
 * @return 0 成功，-1 无最近弃牌，-2 手牌不足两张，-3 副露空间不足。
 */
int engine_claim_pong(GameState* s, int player);

/**
 * @brief 申明吃牌（Chow）。
 * * 玩家吃最近被打出的牌 last_discard_tile。
 * **注意：通常规则只允许下家吃牌，调用者需在 API 调用前保证规则有效性。**
 * * @param s 指向 GameState 结构体。
 * @param player 吃牌的玩家编号 (0..3)。
 * @param start_tile 形成顺子的起始牌值（例如吃 4-5-6 则传 4）。
 * @return 0 成功，-1 无最近弃牌，-2 顺子不包含弃牌，-3 跨花色边界，-4 手中缺少所需牌，-5 副露空间不足。
 */
int engine_claim_chow(GameState* s, int player, int start_tile);

/**
 * @brief 申明杠牌（Kong）。
 * * 根据类型完成明杠、暗杠或加杠操作。
 * 成功后从手牌中移除/副露中升级牌，添加副露，并将出牌权交给自己。
 * 杠牌后通常需要补牌（该 API **不**执行补牌操作，需外部调用 `engine_draw`）。
 * * @param s 指向 GameState 结构体。
 * @param player 杠牌的玩家编号 (0..3)。
 * @param kong_type 杠的类型：0 明杠（别人弃牌），1 暗杠（手中4张），2 加杠（已有碰，补第4张）。
 * @param tile 杠的牌值 (0..33)。
 * @return 0 成功，非0 失败代码（如 -1 类型/牌值不匹配，-2 手牌不足等）。
 */
int engine_claim_kong(GameState* s, int player, int kong_type, int tile);

// -------------------- 胡牌与番型判定 --------------------

/**
 * @brief 基础胡牌判定（可和牌型，不考虑番数）。
 * * 检查手牌 HandCounts 加上 incoming_tile 是否能组成 M*面子 + 1*将牌 的结构（包括七对）。
 * * @param hand_in 玩家当前的手牌计数。
 * @param incoming_tile 摸入/吃入/碰入/杠入/点炮的牌值，-1 表示只检查当前手牌（总数应为 14/mod 3 == 2）。
 * @return true 表示手牌可胡，false 表示不能胡。
 */
bool engine_can_win(const HandCounts* hand_in, int incoming_tile);

/**
 * @brief 判定是否为七对。
 * * 检查手牌是否恰好由 7 个对子组成（总计 14 张牌）。
 * * @param hand 玩家手牌计数。
 * @return 1 是七对，0 不是。
 */
int engine_is_seven_pairs(const HandCounts* hand);

/**
 * @brief 判定是否为碰碰胡（全刻子）。
 * * 检查手牌加上听牌是否能拆成刻子（或杠）和一对将。
 * * @param hand 玩家手牌计数。
 * @param incoming_tile 摸入/点炮的牌值（-1 表示只检查当前手牌，需满足 14 张）。
 * @return 1 是碰碰胡，0 不是。
 */
int engine_is_all_pungs(const HandCounts* hand, int incoming_tile);

/**
 * @brief 判定是否为清一色。
 * * 检查手牌加上听牌是否只包含同一花色的数字牌（万、条、筒之一），且不包含字牌。
 * * @param hand 玩家手牌计数。
 * @param incoming_tile 摸入/点炮的牌值（-1 表示只检查当前手牌）。
 * @return 1 是清一色，0 不是。
 */
int engine_is_flush(const HandCounts* hand, int incoming_tile);

// -------------------- 计分 --------------------

/**
 * @brief 基础计分。
 * * 根据胡牌玩家的手牌和胡牌方式计算基础番数（仅为示例逻辑，需根据具体麻将规则调整）。
 * * @param s GameState 结构体。
 * @param winner 胡牌玩家编号 (0..3)。
 * @param winning_tile 胡的牌值 (0..33)。
 * @return 计算出的番数/点数。
 */
int engine_score_basic(const GameState* s, int winner, int winning_tile);

// -------------------- 状态导出 --------------------

/**
 * @brief 导出 JSON 形式的游戏状态到缓冲区。
 * * 将 GameState 的核心信息序列化为一个紧凑的 JSON 字符串。
 * * @param s 指向 GameState 结构体。
 * @param out 目标缓冲区。
 * @param maxlen 缓冲区的最大长度。
 * @return 实际写入的字节数（不包括空字符），-1 表示缓冲不足或错误。
 */
int engine_serialize_state_json(const GameState* s, char* out, int maxlen);

#endif // MAHJONG_ENGINE_H