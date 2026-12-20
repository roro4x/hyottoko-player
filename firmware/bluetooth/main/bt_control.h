/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_BT_CONTROL_H
#define HYOTTOKO_BT_CONTROL_H
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#define BT_CTRL_CANDIDATES 8u
#define BT_CTRL_MAX_ACTIONS 3u
typedef enum {
 BC_IDLE, BC_SCANNING, BC_CANCELLING, BC_RESOLVING, BC_CONFIRM,
 BC_CONNECTING, BC_CONNECTED, BC_DISCONNECTING, BC_RETRY, BC_FAULT, BC_VERIFY
} bc_state;
typedef enum {
 BC_REASON_NONE, BC_REASON_NO_SINK, BC_REASON_AMBIGUOUS, BC_REASON_OVERFLOW,
 BC_REASON_INCOMPLETE, BC_REASON_CANCELLED, BC_REASON_TIMEOUT,
 BC_REASON_CONNECT_FAILED, BC_REASON_SDK_ERROR
} bc_reason;
typedef enum {
 BC_TICK, BC_READY, BC_PAIR, BC_PLAY, BC_FOUND, BC_SCAN_DONE,
 BC_SERVICE, BC_LINK_UP, BC_LINK_DOWN, BC_NEXT, BC_PREVIOUS, BC_PROBE_READY
} bc_event_kind;
typedef struct {bc_event_kind kind;uint8_t address[6];bool success,sink;} bc_event;
typedef enum {
 BC_ACT_SCAN, BC_ACT_CANCEL_SCAN, BC_ACT_SERVICE, BC_ACT_CONNECT,
 BC_ACT_DISCONNECT, BC_ACT_STORE, BC_ACT_AUDIO_START, BC_ACT_AUDIO_PROBE
} bc_action_kind;
typedef struct {bc_action_kind kind;uint8_t address[6];} bc_action;
typedef struct {size_t count;bc_action items[BT_CTRL_MAX_ACTIONS];} bc_actions;
typedef enum {BC_AFTER_RETRY,BC_AFTER_SCAN,BC_AFTER_CHOOSE,BC_AFTER_CANCEL} bc_disconnect_next;
typedef struct {
 bc_state state;bc_reason reason;bool ready,saved_valid,save_dirty,cancel_resolve,auto_connect,trial,probe_ready;
 uint8_t saved[6],target[6],candidates[BT_CTRL_CANDIDATES][6],selected[6];
 uint8_t qualified[BT_CTRL_CANDIDATES][6];
 uint8_t count,index,sinks,attempts,selection;
 bc_disconnect_next after_disconnect;int8_t choice_direction;
 bool incomplete,overflow;
 uint32_t deadline,choice_at;
 /* Fault fences preserve the outstanding operation until its terminal event. */
 bc_state fence;
} bt_control;
bool bt_address_valid(const uint8_t address[6]);
void bt_control_init(bt_control *c,const uint8_t saved[6]);
void bt_control_step(bt_control *c,const bc_event *e,uint32_t now,bc_actions *out);
void bt_control_call_failed(bt_control *c,const bc_action *a,uint32_t now);
void bt_control_store_result(bt_control *c,bool success);
bool bt_control_pairing_allowed(const bt_control *c,const uint8_t address[6]);
#endif
