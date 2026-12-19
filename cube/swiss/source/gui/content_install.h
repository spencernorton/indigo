#ifndef CONTENT_INSTALL_H
#define CONTENT_INSTALL_H

#include <stdbool.h>
#include <stddef.h>

/* Menu-thread hooks for optional artwork and Library discovery on the
 * current device. The catalog parser in ui_content.h stays host-only safe. */
void updateOfferLayout(int layout);
size_t libraryManualIds(char (*ids)[7], size_t capacity, bool *partial, bool *cancelled);

#endif
