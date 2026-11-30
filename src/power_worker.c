#include "power_worker.h"

#include <psp2/kernel/processmgr.h>
#include <psp2/kernel/threadmgr.h>
#include <stddef.h>
#include <stdint.h>

#define WORKER_TICK_INTERVAL_US (1000U * 1000U)
#define EVF_BIT_WAKE (1U << 0)
#define EVF_BIT_STOP (1U << 1)

static int g_mode = CAFFEINE_MODE_OFF;
static int g_running = 0;
static SceUID g_worker_thread = -1;
static SceUID g_wake_evf = -1;

static void apply_power_tick(CaffeineMode mode) {
    switch (mode) {
        case CAFFEINE_MODE_AWAKE:
            /* Allow dimming & OLED off; disable auto-suspend only (1). */
            sceKernelPowerTick(SCE_KERNEL_POWER_TICK_DISABLE_AUTO_SUSPEND);
            break;
        case CAFFEINE_MODE_KEEP_ON:
            /* Allow dimming; disable auto-suspend (1) and OLED off (4). */
            sceKernelPowerTick(SCE_KERNEL_POWER_TICK_DISABLE_AUTO_SUSPEND);
            sceKernelPowerTick(SCE_KERNEL_POWER_TICK_DISABLE_OLED_OFF);
            break;
        case CAFFEINE_MODE_NO_DIM:
            /* Disable dimming, OLED off, and auto-suspend (0). */
            sceKernelPowerTick(SCE_KERNEL_POWER_TICK_DEFAULT);
            break;
        case CAFFEINE_MODE_OFF:
        default:
            break;
    }
}

/*
 * Pure kernel worker thread: never touches ScePaf, allocates PAF memory, or
 * constructs PAF objects.
 */
static int power_worker_entry(SceSize args, void* argp) {
    (void)args;
    (void)argp;

    while (__atomic_load_n(&g_running, __ATOMIC_ACQUIRE) != 0) {
        const CaffeineMode mode = (CaffeineMode)__atomic_load_n(&g_mode, __ATOMIC_ACQUIRE);
        apply_power_tick(mode);

        if (g_wake_evf >= 0) {
            SceUInt timeout = WORKER_TICK_INTERVAL_US;
            unsigned int out_bits = 0;
            (void)sceKernelWaitEventFlag(g_wake_evf,
                                         EVF_BIT_WAKE | EVF_BIT_STOP,
                                         SCE_EVENT_WAITOR | SCE_EVENT_WAITCLEAR,
                                         &out_bits,
                                         &timeout);
        } else {
            sceKernelDelayThread(WORKER_TICK_INTERVAL_US);
        }
    }

    return 0;
}

int caffeine_power_worker_start(void) {
    if (g_worker_thread >= 0) {
        return 0;
    }

    __atomic_store_n(&g_mode, (int)CAFFEINE_MODE_OFF, __ATOMIC_RELEASE);
    __atomic_store_n(&g_running, 1, __ATOMIC_RELEASE);

    g_wake_evf = sceKernelCreateEventFlag("caffeine_evf", SCE_EVENT_WAITSINGLE, 0, NULL);

    g_worker_thread =
        sceKernelCreateThread("caffeine_worker", power_worker_entry, 0x10000100, 0x4000, 0, 0, NULL);
    if (g_worker_thread < 0) {
        __atomic_store_n(&g_running, 0, __ATOMIC_RELEASE);
        if (g_wake_evf >= 0) {
            sceKernelDeleteEventFlag(g_wake_evf);
            g_wake_evf = -1;
        }
        return g_worker_thread;
    }

    const int ret = sceKernelStartThread(g_worker_thread, 0, NULL);
    if (ret < 0) {
        __atomic_store_n(&g_running, 0, __ATOMIC_RELEASE);
        sceKernelDeleteThread(g_worker_thread);
        g_worker_thread = -1;
        if (g_wake_evf >= 0) {
            sceKernelDeleteEventFlag(g_wake_evf);
            g_wake_evf = -1;
        }
        return ret;
    }

    return 0;
}

void caffeine_power_worker_stop(void) {
    __atomic_store_n(&g_mode, (int)CAFFEINE_MODE_OFF, __ATOMIC_RELEASE);
    __atomic_store_n(&g_running, 0, __ATOMIC_RELEASE);

    if (g_wake_evf >= 0) {
        sceKernelSetEventFlag(g_wake_evf, EVF_BIT_STOP);
    }

    if (g_worker_thread >= 0) {
        sceKernelWaitThreadEnd(g_worker_thread, NULL, NULL);
        sceKernelDeleteThread(g_worker_thread);
        g_worker_thread = -1;
    }

    if (g_wake_evf >= 0) {
        sceKernelDeleteEventFlag(g_wake_evf);
        g_wake_evf = -1;
    }
}

CaffeineMode caffeine_power_get_mode(void) {
    const int val = __atomic_load_n(&g_mode, __ATOMIC_ACQUIRE);
    if (val < (int)CAFFEINE_MODE_OFF) {
        return CAFFEINE_MODE_OFF;
    }
    if (val >= (int)CAFFEINE_MODE_COUNT) {
        return CAFFEINE_MODE_NO_DIM;
    }
    return (CaffeineMode)val;
}

void caffeine_power_set_mode(CaffeineMode mode) {
    const int val = (int)mode;
    if (val < (int)CAFFEINE_MODE_OFF) {
        mode = CAFFEINE_MODE_OFF;
    } else if (val >= (int)CAFFEINE_MODE_COUNT) {
        mode = CAFFEINE_MODE_NO_DIM;
    }

    __atomic_store_n(&g_mode, (int)mode, __ATOMIC_RELEASE);
    if (g_wake_evf >= 0) {
        sceKernelSetEventFlag(g_wake_evf, EVF_BIT_WAKE);
    }
}
