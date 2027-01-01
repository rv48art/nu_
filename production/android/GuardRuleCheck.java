// SPDX-License-Identifier: GPL-3.0-or-later
import art.nu.home.Nu;
import java.io.*;
import java.util.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

/** Run the original Guard compiler and interpreter on reviewed, local cases. */
public final class GuardRuleCheck {
    private static String text(String name) throws IOException {
        return new String(Files.readAllBytes(Paths.get(name)), StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        Nu compiler;
        try (FileInputStream in = new FileInputStream("tokens.txt")) {
            compiler = new Nu(in);
        }
        Map<String,String> words = new HashMap<>();
        Map<String,String> symbols = new HashMap<>();
        Set<String> used = new HashSet<>();
        for (String key : Arrays.asList("Engine","Excerpt","NextCheck","Protection","ScanPower",
                "Vpn","WebScope","Database","FactoryName","FileIntegrity","PackageScope","Release")) {
            String program = text(key+".nu");
            words.put(key, program);
            symbols.put(key, compiler.notation(program,true));
        }
        int count = 0;
        try (BufferedReader tests = Files.newBufferedReader(Paths.get("cases.tsv"), StandardCharsets.US_ASCII)) {
            for (String line; (line=tests.readLine()) != null; ) {
                String[] row = line.split("\t",-1);
                if (row.length != 4 || !words.containsKey(row[0])) throw new AssertionError("Unexpected case");
                String key = row[0];
                Map<String,String> values = new HashMap<>();
                for (String pair : row[1].split(",")) {
                    String[] kv = pair.split("=", -1);
                    if (kv.length != 2 || values.put(kv[0],kv[1]) != null)
                        throw new AssertionError("Unexpected input "+key);
                }
                byte[] expected = Base64.getDecoder().decode(row[2]);
                byte[] named = compiler.compile(words.get(key),values);
                byte[] glyph = compiler.compile(symbols.get(key),values);
                if (!Arrays.equals(expected,named) || !Arrays.equals(named,glyph)
                        || !compiler.run(named).equals(Collections.singletonList(Long.valueOf(row[3]))))
                    throw new AssertionError("Check decision "+(count+1)+" for "+key);
                used.add(key);
                count++;
            }
        }
        if (!used.equals(words.keySet())) throw new AssertionError("Unexercised programs");
        System.out.println("PASS "+count+" "+used.size());
    }
}
