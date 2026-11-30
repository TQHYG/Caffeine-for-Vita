#ifndef CAFFEINE_IMPOSE_H
#define CAFFEINE_IMPOSE_H

#include <paf.h>
#include <stdint.h>

extern "C" {
#include "power_worker.h"
}

namespace caffeine {

/** Quick Menu root vertical scrolling box (SceShell impose_plugin). */
extern const uint32_t kQuickMenuBoxId;

/** Widget ID of our top-level row group (used to guard against duplicate injection). */
extern const char* const kIdRow;

/**
 * Self-owning Quick Menu UI controller for Caffeine.
 *
 * Instantiated on the SceShell main thread when the Quick Menu opens; unregisters its update
 * callback and deletes itself as soon as the Quick Menu closes.
 */
class CaffeineImpose {
   public:
    CaffeineImpose(paf::Plugin* plugin, paf::ui::Widget* impose_root, paf::ui::Widget* box);
    ~CaffeineImpose();

    CaffeineImpose(const CaffeineImpose&) = delete;
    CaffeineImpose& operator=(const CaffeineImpose&) = delete;

    bool failed() const { return failed_; }

    static void update(void* arg);
    static void on_button(int32_t type, paf::ui::Handler* self, paf::ui::Event* event, void* userdata);

   private:
    paf::ui::Widget* child(const char* name) const;
    paf::ui::Widget* create_separator() const;
    void destroy_separators();
    void apply_mode(CaffeineMode mode);
    static void set_button_enabled(paf::ui::Widget* button, bool enabled);

    paf::Plugin* plugin_ = NULL;
    paf::ui::Widget* impose_root_ = NULL;
    paf::ui::Widget* box_ = NULL;

    paf::ui::Widget* top_separator_ = NULL;
    paf::ui::Widget* bottom_separator_ = NULL;
    paf::ui::Widget* row_ = NULL;
    paf::ui::Widget* title_ = NULL;
    paf::ui::Widget* status_ = NULL;
    paf::ui::Widget* btn_prev_ = NULL;
    paf::ui::Widget* btn_next_ = NULL;

    CaffeineMode applied_mode_ = CAFFEINE_MODE_OFF;
    bool applied_valid_ = false;
    bool failed_ = false;
};

}  // namespace caffeine

#endif  // CAFFEINE_IMPOSE_H
