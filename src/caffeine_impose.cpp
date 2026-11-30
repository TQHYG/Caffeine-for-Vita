#include "caffeine_impose.h"

#include <stddef.h>

namespace caffeine {

const uint32_t kQuickMenuBoxId = 0x0EE0C8AFU;
const char* const kIdRow = "caffeine_row";

namespace {

/** System separator plane, matching Sony's impose_plugin.xml and PSVshellPlus. */
const uint32_t kSeparatorNameId = 0x7AC075F7U;
const uint32_t kSeparatorStyleId = 0x26C7781EU;
const float kSeparatorWidth = 835.0F;
const float kSeparatorHeight = 20.0F;

/** Resource IDs matching resource/caffeine.xml. */
const char* const kTemplateId = "caffeine_template";
const char* const kIdTitle = "caffeine_title";
const char* const kIdStatus = "caffeine_status";
const char* const kIdBtnPrev = "caffeine_btn_prev";
const char* const kIdBtnNext = "caffeine_btn_next";

/** First group widget inserted by PSVshellPlus in the Quick Menu box. */
const char* const kPsvsTitleGroupId = "psvs_group_impose_title";

const wchar_t* const kModeLabels[CAFFEINE_MODE_COUNT] = {
    L"Off",
    L"Awake",
    L"Keep On",
    L"No Dim",
};

int32_t child_index(paf::ui::Widget* parent, paf::ui::Widget* widget) {
    if (parent == NULL || widget == NULL) {
        return -1;
    }
    const int32_t count = parent->GetChildrenNum();
    for (int32_t i = 0; i < count; i++) {
        if (parent->GetChild(i) == widget) {
            return i;
        }
    }
    return -1;
}

bool type_contains(paf::ui::Widget* widget, const char* needle) {
    if (widget == NULL || needle == NULL) {
        return false;
    }
    const char* type = widget->GetTypeName();
    if (type == NULL) {
        return false;
    }
    for (const char* h = type; *h != '\0'; h++) {
        const char* p = h;
        const char* n = needle;
        while (*p != '\0' && *n != '\0' && *p == *n) {
            p++;
            n++;
        }
        if (*n == '\0') {
            return true;
        }
    }
    return false;
}

/**
 * In Sony's Quick Menu box (0x0EE0C8AF), content sections are `group` widgets while direct `plane`
 * children are ruled horizontal separators (835x20).
 */
bool is_separator_widget(paf::ui::Widget* widget) { return type_contains(widget, "plane"); }

paf::ui::Widget* top_level_child(paf::ui::Widget* container, paf::ui::Widget* descendant, int depth) {
    if (container == NULL || descendant == NULL || depth > 8) {
        return NULL;
    }
    const int32_t count = container->GetChildrenNum();
    for (int32_t i = 0; i < count; i++) {
        paf::ui::Widget* entry = container->GetChild(i);
        if (entry == descendant) {
            return entry;
        }
        if (top_level_child(entry, descendant, depth + 1) != NULL) {
            return entry;
        }
    }
    return NULL;
}

/**
 * Find the anchor widget to place Caffeine directly above PSVshellPlus when PSVshellPlus is already
 * present in the Quick Menu box.
 *
 * PSVshellPlus inserts `[psvs_sep0, psvs_group_impose_title, ...]`. When `psvs_sep0` is directly
 * ahead of `psvs_group_impose_title`, we anchor on `psvs_sep0` so that PSVshellPlus keeps its own
 * leading separator between our row and PSVshellPlus without creating duplicate lines.
 */
paf::ui::Widget* find_psvshell_anchor(paf::ui::Widget* box, bool* anchor_is_separator) {
    if (anchor_is_separator != NULL) {
        *anchor_is_separator = false;
    }
    if (box == NULL) {
        return NULL;
    }

    paf::ui::Widget* title = box->FindChild(paf::IDParam(kPsvsTitleGroupId));
    if (title == NULL) {
        return NULL;
    }

    paf::ui::Widget* direct = top_level_child(box, title, 0);
    if (direct == NULL) {
        return NULL;
    }

    const int32_t idx = child_index(box, direct);
    if (idx > 0) {
        paf::ui::Widget* prev = box->GetChild(idx - 1);
        if (is_separator_widget(prev)) {
            if (anchor_is_separator != NULL) {
                *anchor_is_separator = true;
            }
            return prev;
        }
    }

    return direct;
}

}  // namespace

CaffeineImpose::CaffeineImpose(paf::Plugin* plugin, paf::ui::Widget* impose_root, paf::ui::Widget* box)
    : plugin_(plugin), impose_root_(impose_root), box_(box) {
    if (plugin_ == NULL || impose_root_ == NULL || box_ == NULL) {
        failed_ = true;
        return;
    }

    bool anchor_is_sep = false;
    paf::ui::Widget* anchor = find_psvshell_anchor(box_, &anchor_is_sep);

    // Create an upper separator only when the slot right before our target position does not
    // already end with a separator plane.
    if (anchor != NULL) {
        const int32_t anchor_idx = child_index(box_, anchor);
        paf::ui::Widget* before_anchor = (anchor_idx > 0) ? box_->GetChild(anchor_idx - 1) : NULL;
        if (anchor_idx > 0 && !is_separator_widget(before_anchor)) {
            top_separator_ = create_separator();
        }
    } else {
        const int32_t count = box_->GetChildrenNum();
        paf::ui::Widget* last = (count > 0) ? box_->GetChild(count - 1) : NULL;
        if (count > 0 && !is_separator_widget(last)) {
            top_separator_ = create_separator();
        }
    }

    paf::Plugin::TemplateOpenParam template_param;
    plugin_->TemplateOpen(box_, paf::IDParam(kTemplateId), template_param);

    row_ = child(kIdRow);
    title_ = child(kIdTitle);
    status_ = child(kIdStatus);
    btn_prev_ = child(kIdBtnPrev);
    btn_next_ = child(kIdBtnNext);

    if (row_ == NULL || status_ == NULL || btn_prev_ == NULL || btn_next_ == NULL) {
        destroy_separators();
        failed_ = true;
        return;
    }

    if (anchor != NULL) {
        // If PSVshellPlus did not have a leading separator of its own, insert one between us.
        if (!anchor_is_sep) {
            bottom_separator_ = create_separator();
        }
        // Widget::SetBehind() queues deferred restruct moves processed in FIFO order on the same
        // frame, placing [optional top_separator_] -> row_ -> [optional bottom_separator_] directly
        // ahead of `anchor` and marking the Box layouter dirty safely.
        if (top_separator_ != NULL) {
            top_separator_->SetBehind(anchor);
        }
        row_->SetBehind(anchor);
        if (bottom_separator_ != NULL) {
            bottom_separator_->SetBehind(anchor);
        }
    }

    if (title_ != NULL) {
        title_->SetString(paf::wstring(L"Caffeine"));
    }
    btn_prev_->SetString(paf::wstring(L"<"));
    btn_next_->SetString(paf::wstring(L">"));

    // CB_BTN_DECIDE fires reliably for both touch input and D-pad + Cross button input.
    btn_prev_->AddEventCallback(paf::ui::ButtonBase::CB_BTN_DECIDE, &CaffeineImpose::on_button, this);
    btn_next_->AddEventCallback(paf::ui::ButtonBase::CB_BTN_DECIDE, &CaffeineImpose::on_button, this);

    apply_mode(caffeine_power_get_mode());

    paf::common::MainThreadCallList::Register(&CaffeineImpose::update, this);
}

CaffeineImpose::~CaffeineImpose() {
    paf::common::MainThreadCallList::Unregister(&CaffeineImpose::update, this);
}

paf::ui::Widget* CaffeineImpose::child(const char* name) const {
    if (box_ == NULL || name == NULL) {
        return NULL;
    }
    return box_->FindChild(paf::IDParam(name));
}

paf::ui::Widget* CaffeineImpose::create_separator() const {
    paf::Plugin* impose = paf::Plugin::Find("impose_plugin");
    if (impose == NULL) {
        return NULL;
    }

    paf::ui::Widget* sep =
        impose->CreateWidget(box_, "plane", paf::IDParam(kSeparatorNameId), paf::IDParam(kSeparatorStyleId));
    if (sep == NULL) {
        return NULL;
    }

    sep->SetSize(paf::math::v4(kSeparatorWidth, kSeparatorHeight, 0.0F, 0.0F));
    return sep;
}

void CaffeineImpose::destroy_separators() {
    if (top_separator_ != NULL) {
        top_separator_->DestroyWidget();
        top_separator_ = NULL;
    }
    if (bottom_separator_ != NULL) {
        bottom_separator_->DestroyWidget();
        bottom_separator_ = NULL;
    }
}

void CaffeineImpose::set_button_enabled(paf::ui::Widget* button, bool enabled) {
    if (button == NULL) {
        return;
    }
    paf::ui::ButtonBase* native = reinterpret_cast<paf::ui::ButtonBase*>(button);
    if (enabled) {
        native->Enable(true);
    } else {
        native->Disable(true);
    }
}

void CaffeineImpose::apply_mode(CaffeineMode mode) {
    if (failed_ || status_ == NULL) {
        return;
    }
    const int val = static_cast<int>(mode);
    if (val < static_cast<int>(CAFFEINE_MODE_OFF)) {
        mode = CAFFEINE_MODE_OFF;
    } else if (val >= static_cast<int>(CAFFEINE_MODE_COUNT)) {
        mode = CAFFEINE_MODE_NO_DIM;
    }

    if (applied_valid_ && applied_mode_ == mode) {
        return;
    }

    status_->SetString(paf::wstring(kModeLabels[mode]));
    set_button_enabled(btn_prev_, mode > CAFFEINE_MODE_OFF);
    set_button_enabled(btn_next_, mode < CAFFEINE_MODE_NO_DIM);

    applied_mode_ = mode;
    applied_valid_ = true;
}

void CaffeineImpose::on_button(int32_t type, paf::ui::Handler* self, paf::ui::Event* event, void* userdata) {
    (void)type;
    (void)event;

    CaffeineImpose* obj = reinterpret_cast<CaffeineImpose*>(userdata);
    paf::ui::Widget* widget = reinterpret_cast<paf::ui::Widget*>(self);
    if (obj == NULL || widget == NULL) {
        return;
    }

    const uint32_t id = widget->GetName().GetIDHash();
    const CaffeineMode current = caffeine_power_get_mode();
    CaffeineMode next = current;

    if (id == paf::IDParam(kIdBtnPrev).GetIDHash()) {
        if (current > CAFFEINE_MODE_OFF) {
            next = static_cast<CaffeineMode>(static_cast<int>(current) - 1);
        }
    } else if (id == paf::IDParam(kIdBtnNext).GetIDHash()) {
        if (current < CAFFEINE_MODE_NO_DIM) {
            next = static_cast<CaffeineMode>(static_cast<int>(current) + 1);
        }
    } else {
        return;
    }

    if (next != current) {
        caffeine_power_set_mode(next);
        obj->apply_mode(next);
    }
}

void CaffeineImpose::update(void* arg) {
    CaffeineImpose* self = reinterpret_cast<CaffeineImpose*>(arg);
    if (self == NULL) {
        return;
    }

    // The Quick Menu was closed: our widgets were destroyed with it, so release the controller.
    if (self->impose_root_ == NULL || self->impose_root_->FindChild(paf::IDParam(kQuickMenuBoxId)) == NULL) {
        delete self;
        return;
    }
}

}  // namespace caffeine
