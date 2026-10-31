#include <furi.h>
#include <toolbox/version.h>

int32_t baseline_app(void* context) {
    (void)context;

    const Version* v1 = version_get();
    const Version* v2 = version_get();

    furi_check(v1 != NULL);
    furi_check(v2 != NULL);
    furi_check(v1 == v2);

    const char* githash_explicit = version_get_githash(v1);
    const char* githash_null = version_get_githash(NULL);
    furi_check(githash_explicit != NULL);
    furi_check(githash_null != NULL);
    furi_check(strcmp(githash_explicit, githash_null) == 0);

    const char* gitbranch_explicit = version_get_gitbranch(v1);
    const char* gitbranch_null = version_get_gitbranch(NULL);
    furi_check(gitbranch_explicit != NULL);
    furi_check(gitbranch_null != NULL);
    furi_check(strcmp(gitbranch_explicit, gitbranch_null) == 0);

    return 0;
}
