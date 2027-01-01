// SPDX-License-Identifier: GPL-3.0-or-later
package art.nu.home;
import java.util.List;

/** A single VM for one explicitly approved read. No file or Android APIs in the VM. */
public final class FileSession {
    private final Machine machine;
    public FileSession(Nu compiler,String source){
        machine=new Machine(compiler.compile(source));
    }
    public List<Object> event(Object[] values){return machine.event(values);}
}
