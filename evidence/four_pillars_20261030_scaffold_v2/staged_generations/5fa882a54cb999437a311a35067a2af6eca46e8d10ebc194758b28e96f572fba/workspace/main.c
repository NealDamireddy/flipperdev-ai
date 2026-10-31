#include <furi.h>
#include <furi/version.h>

int32_t baseline_app(void* context) {
    (void)context;

    // Get the current Version handle twice
    const FuriVersion* version_handle_1 = furi_version_get();
    const FuriVersion* version_handle_2 = furi_version_get();

    // Verify it is nonnull
    furi_check(version_handle_1 != NULL);
    furi_check(version_handle_2 != NULL);

    // Verify it is stable (same pointer)
    furi_check(version_handle_1 == version_handle_2);

    // Get githash and gitbranch with explicit handle
    const char* githash_explicit = furi_version_get_githash(version_handle_1);
    const char* gitbranch_explicit = furi_version_get_gitbranch(version_handle_1);

    // Get githash and gitbranch with NULL handle
    const char* githash_null = furi_version_get_githash(NULL);
    const char* gitbranch_null = furi_version_get_gitbranch(NULL);

    // Verify they return the same strings
    furi_check(githash_explicit != NULL);
    furi_check(gitbranch_explicit != NULL);
    furi_check(githash_null != NULL);
    furi_check(gitbranch_null != NULL);

    furi_check(strcmp(githash_explicit, githash_null) == 0);
    furi_check(strcmp(gitbranch_explicit, gitbranch_null) == 0);

    return 0;
}
