#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stdarg.h>
#include <string.h>
#include <stdio.h>
#include <furi.h>
#include <furi/core/string.h>
#include <core/common_defines.h>
typedef struct Storage Storage;
typedef struct File File;
typedef enum { FSAM_READ = 1, FSAM_WRITE = 2, FSAM_READ_WRITE = 3 } FS_AccessMode;
typedef enum {
    FSOM_OPEN_EXISTING = 1,
    FSOM_OPEN_ALWAYS = 2,
    FSOM_OPEN_APPEND = 4,
    FSOM_CREATE_NEW = 8,
    FSOM_CREATE_ALWAYS = 16
} FS_OpenMode;
typedef enum { FSE_OK, FSE_NOT_READY, FSE_EXIST, FSE_NOT_EXIST } FS_Error;
/* Declarations only: pure CRC buffer probes dead-strip the file-backed path. */
bool storage_file_is_open(File* file);
bool storage_file_seek(File* file, uint32_t offset, bool from_start);
uint64_t storage_file_size(File* file);
size_t storage_file_read(File* file, void* buffer, size_t bytes_to_read);
