
import hashlib
import mmap
import struct
import shutil
import os
from pathlib import Path

BASE = Path(
    r"C:\Program Files (x86)\Steam\steamapps"
    r"\common\TheEvilWithin\base"
)

SOURCE = "claws_of_the_horde.tangoresource"
ANCHOR = b"gameflag/00default.db\x00file\x00"

CHAPTERS = [
    "an_emergency_call",
    "remnants",
    "the_patient",
    "inner_recesses",
    "losing_grip_on_ourselves",
    "the_keeper",
    "a_planted_seed_will_grow",
    "the_cruelest_intentions",
    "the_craftsmans_tools",
    "reunion",
    "the_ride",
    "casualties",
    "ulterior_motives",
    "an_evil_within"
]

TARGETS = {
    "MODEL":
        "generated/nextgen/characters/pl/pl0000/"
        "model/pl0000_ng.bmd6model",

    "MATERIAL":
        "generated/decls/material/characters/pl/pl0010/"
        "model/texture/pl0010_hair_c_ng.decl",

    "TEXTURE":
        "generated/textures/characters/pl/pl0010/"
        "model/texture/pl0010_hair_c_ng.bimage"
}

DONOR_HASHES = {
    "MODEL":
        "b698800818736348921bd58513360754b684ea8ab1a1c9c9a829d1c61cf300ae",
    "MATERIAL":
        "a9147997cce38367d521415d84169125a7d6ed055a4433468b34f9b80e6a561c",
    "TEXTURE":
        "55ab37dab89d17aa6ee0c8dda1c87d4d56a7523bf3ef06f26c1061a8001f9d7c"
}

ORIGINAL_HASHES = {
    "MODEL": {
        "c802c3cd87f2a965e4e54f5f33635a446f61acb37b23d8b629beeec7e04c2174"
    },
    "MATERIAL": {
        "548e76f4d1ddc05642f89b7c8d620bd96d8e4cbc899856eb815cbb4a49ec327d",
        "347c5691c51a103cbf6ebffd812de5206afc6750ab4ea7427996a01e461edf88",
        "08a5b07709a54b2c7be3b1d6403ff13bc51ee8b0b896778607a1bd331e4e36ef"
    },
    "TEXTURE": {
        "b99c0b980f678aef08cd9f97c37a4319f8d21ddf829de3f69fca8d81de7c2e2a"
    }
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parse(data):

    require(
        data[:4] == bytes.fromhex("2394abcd"),
        "Invalid archive magic"
    )

    mappings = struct.unpack_from(">I", data, 4)[0]
    require(0 < mappings < 100000, "Invalid mappings")

    pos = 8

    for _ in range(mappings):
        for _ in range(2):
            size = struct.unpack_from("<I", data, pos)[0]
            require(size <= 4096, "Invalid mapping")
            pos += 4 + size
        pos += 4

    header = pos

    index, index_size = struct.unpack_from(
        ">II", data, header
    )

    require(
        header + 8 < index
        and index + index_size == len(data),
        "Unsupported archive index"
    )

    anchor = data.find(ANCHOR, index)
    require(anchor >= index + 4, "Manifest not found")

    count = struct.unpack_from(
        ">I", data, anchor - 4
    )[0]

    require(0 < count < 200000, "Invalid manifest")

    names = []
    pos = anchor

    for _ in range(count):
        end = data.find(b"\x00", pos, pos + 8192)
        require(end >= 0, "Invalid manifest name")

        names.append(
            data[pos:end].decode(
                "ascii", errors="replace"
            ).lower()
        )
        pos = end + 1

    table = pos
    cursor = header + 8
    rows = []
    targets = {}

    lookup = {
        name: label for label, name in TARGETS.items()
    }

    while cursor < index:

        rid, offset, packed, unpacked = (
            struct.unpack_from(">IIII", data, pos)
        )

        require(
            rid < count
            and offset == cursor
            and packed > 0
            and offset + packed <= index
            and unpacked > 0,
            "Unexpected resource layout"
        )

        row = (rid, offset, packed, unpacked)
        name = names[rid]

        if name in lookup:
            label = lookup[name]
            require(
                label not in targets,
                "Duplicate target"
            )
            targets[label] = len(rows)

        rows.append(row)
        cursor += packed
        pos += 16

    require(cursor == index, "Invalid payload boundary")

    return header, index, table, rows, targets


def get_donor(path):

    result = {}

    with path.open("rb") as f:
        with mmap.mmap(
            f.fileno(), 0, access=mmap.ACCESS_READ
        ) as data:

            _, _, _, rows, targets = parse(data)

            for label in TARGETS:

                require(
                    label in targets,
                    "Missing donor " + label
                )

                _, off, size, decoded = rows[
                    targets[label]
                ]

                blob = data[off:off + size]

                require(
                    sha(blob) == DONOR_HASHES[label],
                    "Wrong Chapter 3 donor: " + label
                )

                result[label] = (blob, decoded)

    return result


def patch_archive(path, donor, backup_dir):

    temp = path.with_suffix(".chief_tmp")
    backup = backup_dir / path.name

    require(not temp.exists(), "Temporary file exists")

    created = False

    try:

        with path.open("rb") as f:
            with mmap.mmap(
                f.fileno(), 0, access=mmap.ACCESS_READ
            ) as data:

                header, index, table, rows, targets = (
                    parse(data)
                )

                replacements = {}
                already_installed = True

                for label in TARGETS:

                    require(
                        label in targets,
                        "Missing " + label
                    )

                    i = targets[label]
                    _, off, size, decoded = rows[i]

                    digest = sha(data[off:off + size])

                    if digest == DONOR_HASHES[label]:
                        continue

                    already_installed = False

                    require(
                        digest in ORIGINAL_HASHES[label],
                        "Unknown original " + label
                    )

                    replacements[i] = donor[label]

                if already_installed:
                    return "ALREADY INSTALLED"

                require(
                    not backup.exists(),
                    "Backup already exists; skipped"
                )

                prefix = bytearray(data[:header + 8])
                footer = bytearray(data[index:])

                delta = 0

                with temp.open("xb") as out:
                    created = True
                    out.write(prefix)

                    for i, row in enumerate(rows):

                        rid, off, packed, decoded = row
                        new_offset = off + delta

                        if i in replacements:
                            blob, new_decoded = replacements[i]
                        else:
                            blob = data[off:off + packed]
                            new_decoded = decoded

                        struct.pack_into(
                            ">IIII",
                            footer,
                            table - index + i * 16,
                            rid,
                            new_offset,
                            len(blob),
                            new_decoded
                        )

                        out.write(blob)
                        delta += len(blob) - packed

                    out.write(footer)

                    out.seek(header)
                    out.write(
                        struct.pack(">I", index + delta)
                    )

                # Verify the rebuilt archive.
                with temp.open("rb") as vf:
                    with mmap.mmap(
                        vf.fileno(),
                        0,
                        access=mmap.ACCESS_READ
                    ) as verified:

                        _, _, _, new_rows, new_targets = (
                            parse(verified)
                        )

                        require(
                            len(new_rows) == len(rows),
                            "Resource count changed"
                        )

                        for label in TARGETS:
                            require(
                                new_targets.get(label)
                                == targets[label],
                                "Target index changed"
                            )

                        for i, old in enumerate(rows):

                            rid, off, size, decoded = old

                            nrid, noff, nsize, ndecoded = (
                                new_rows[i]
                            )

                            require(
                                rid == nrid,
                                "Resource ID changed"
                            )

                            new_blob = verified[
                                noff:noff + nsize
                            ]

                            if i in replacements:

                                expected, expected_size = (
                                    replacements[i]
                                )

                                require(
                                    new_blob == expected
                                    and ndecoded == expected_size,
                                    "Replacement mismatch"
                                )

                            else:

                                require(
                                    new_blob == data[
                                        off:off + size
                                    ]
                                    and ndecoded == decoded,
                                    "Unrelated resource changed"
                                )

        # Only install after validation.
        backup_dir.mkdir(exist_ok=True)

        with path.open("rb") as src:
            with backup.open("xb") as dst:
                shutil.copyfileobj(src, dst)

        require(
            backup.stat().st_size == path.stat().st_size,
            "Incomplete backup"
        )

        os.replace(temp, path)

        return "INSTALLED"

    finally:
        if created and temp.exists():
            temp.unlink()


def main():

    global BASE

    print("=" * 60)
    print("GAMEDEVTRYHARD PRESENTS")
    print("MASTER CHIEF - ALL CHAPTERS")
    print("=" * 60)

    if not BASE.is_dir():

        from tkinter import Tk, filedialog

        root = Tk()
        root.withdraw()

        folder = filedialog.askdirectory(
            title="Select The Evil Within base folder"
        )

        root.destroy()

        if not folder:
            return

        BASE = Path(folder)

    source = BASE / SOURCE

    print("\nChecking working Chapter 3 mod...")
    donor = get_donor(source)

    print("All three donor resources verified.")

    backup_dir = BASE / "MASTER_CHIEF_BACKUPS"

    print("\nClose The Evil Within before installing.")
    print("Original archives will be backed up.")

    if input("Type INSTALL to continue: ").strip() != "INSTALL":
        return

    report = []

    for chapter in CHAPTERS:

        path = BASE / (chapter + ".tangoresource")

        if not path.exists():
            result = "ARCHIVE NOT FOUND"

        else:
            try:
                result = patch_archive(
                    path, donor, backup_dir
                )

            except Exception as error:
                result = "SKIPPED: " + str(error)

        line = f"{chapter}: {result}"

        print(line)
        report.append(line)

    output = (
        Path(__file__).resolve().parent
        / "Master_Chief_Install_Report.txt"
    )

    output.write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    print("\nINSTALLATION FINISHED")
    print("Backups:", backup_dir)
    print("Report:", output)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("ERROR:", error)
    finally:
        input("\nPress Enter to close...")
