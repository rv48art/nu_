// SPDX-License-Identifier: GPL-3.0-or-later
// Read-only compatibility check for the ZIP stream used by Android's DSU service.
// JDK 17+. Handles local headers and ZIP64. Never requests a device.
import java.io.*;
import java.util.*;
import java.util.zip.*;
import java.security.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;

public final class PhoneArchive {
    private static void check(boolean value, String why) throws IOException {
        if (!value) throw new IOException(why);
    }
    private static String sum(byte[] b) {
        return HexFormat.of().formatHex(b);
    }
    public static void main(String[] args) throws Exception {
        check(args.length == 1, "Supply the handset ZIP in its original folder.");
        Path archive=Path.of(args[0]).toAbsolutePath().normalize();
        check(Files.isRegularFile(archive,LinkOption.NOFOLLOW_LINKS) && archive.toRealPath().equals(archive), "Expected a normal file.");
        Path proof=archive.resolveSibling("partition-checks.tsv");
        check(proof.toRealPath().equals(proof) && Files.size(proof)<1024, "Expected the original checksum record.");
        List<String> rows=Files.readAllLines(proof,StandardCharsets.US_ASCII);
        List<String> names=List.of("system.img","system_ext.img","product.img");
        check(rows.size()==4, "Unexpected number of records.");
        String[] header=rows.get(0).split("\t",-1);
        check(header.length==3 && header[0].equals(archive.getFileName().toString()) &&
              Long.parseLong(header[1])==Files.size(archive) && header[2].matches("[a-f0-9]{64}"),"Archive name or size has changed.");
        byte[] block=new byte[1024*1024];
        MessageDigest full=MessageDigest.getInstance("SHA-256");
        try (ZipFile directory=new ZipFile(archive.toFile());
             DigestInputStream input=new DigestInputStream(new BufferedInputStream(Files.newInputStream(archive),8*block.length),full);
             ZipInputStream stream=new ZipInputStream(input,StandardCharsets.UTF_8)) {
            check(directory.size()==3,"Unexpected partitions.");
            for (int i=0;i<names.size();i++) {
                String name=names.get(i);
                String[] row=rows.get(i+1).split("\t",-1);
                check(row.length==3 && name.equals(row[0]) && row[2].matches("[a-f0-9]{64}"),"Missing partition check.");
                long length=Long.parseLong(row[1]);
                check(length%4096L==0 && length>64L*1024*1024 && length<=48L*1024*1024*1024,"Unexpected partition size.");
                ZipEntry local=stream.getNextEntry(),central=directory.getEntry(name);
                check(local!=null && central!=null && name.equals(local.getName()) && !local.isDirectory(), "Unexpected image.");
                check(local.getSize()==length && central.getSize()==length && central.getCompressedSize()==local.getCompressedSize()
                    && central.getCrc()==local.getCrc(), "The partition size or checksum is missing in the stream.");
                MessageDigest hash=MessageDigest.getInstance("SHA-256");
                long total=0;
                for (int size;(size=stream.read(block))>=0;) {
                    total+=size;
                    check(total<=length,"Excess data.");
                    hash.update(block,0,size);
                }
                check(total==length && row[2].equals(sum(hash.digest())), "Digest mismatch for "+name);
                stream.closeEntry();
                System.out.printf("Verified %s | %,d bytes%n", name,total);
            }
            check(stream.getNextEntry()==null, "Unexpected entry.");
            // Bytes already buffered in ZipInputStream passed through the digest.
            while (input.read(block)>=0) { }
        }
        check(sum(full.digest()).equals(header[2]), "The complete archive differs.");
        System.out.println("Verified local headers, full archive and three partition payloads. No device was accessed.");
    }
}
