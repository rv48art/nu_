// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import art.nu.files.Container;
import java.io.*;
import java.util.Base64;
import java.nio.file.*;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Run the same pure Java program and container reader used by a generated APK. */
public final class ReaderChecks {
    public static void main(String[] args)throws Exception{
        BufferedReader in=new BufferedReader(new InputStreamReader(System.in,UTF_8));
        Container codec=new Container(Files.newInputStream(Paths.get(args[0])));
        for(String s;(s=in.readLine())!=null;){
            String[] parts=s.split("\t");
            Path code=Paths.get(parts[1]);
            Path file=Paths.get(parts[2]);
            try(InputStream f=Files.newInputStream(file)){
                Reader reader=new Reader(Files.readAllBytes(code),Integer.parseInt(parts[0]));
                String text=reader.read(f,file.getFileName().toString(),codec);
                System.out.println("OK "+Base64.getEncoder().encodeToString(text.getBytes(UTF_8)));
            }catch(IOException|RuntimeException e){
                System.out.println("ERROR "+e.getClass().getName());
            }
        }
    }
}
