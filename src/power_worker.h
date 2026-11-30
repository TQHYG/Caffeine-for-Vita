#ifndef CAFFEINE_POWER_WORKER_H
#define CAFFEINE_POWER_WORKER_H

#ifdef __cplusplus
extern "C" {
#endif

typedef enum CaffeineMode {
    CAFFEINE_MODE_OFF = 0,
    CAFFEINE_MODE_AWAKE = 1,
    CAFFEINE_MODE_KEEP_ON = 2,
    CAFFEINE_MODE_NO_DIM = 3,
    CAFFEINE_MODE_COUNT = 4
} CaffeineMode;

/**
 * Start the pure-kernel background power tick worker thread.
 * Always initializes the mode to CAFFEINE_MODE_OFF on boot.
 *
 * @return 0 on success, negative error code on failure.
 */
int caffeine_power_worker_start(void);

/**
 * Stop the background worker thread and release its kernel objects.
 */
void caffeine_power_worker_stop(void);

/**
 * Read the current keep-awake mode atomically.
 */
CaffeineMode caffeine_power_get_mode(void);

/**
 * Update the keep-awake mode atomically and wake the worker immediately.
 */
void caffeine_power_set_mode(CaffeineMode mode);

#ifdef __cplusplus
}
#endif

#endif /* CAFFEINE_POWER_WORKER_H */
