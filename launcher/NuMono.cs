// SPDX-License-Identifier: GPL-3.0-or-later
using System;
using System.Drawing;
using System.Drawing.Text;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;

namespace NuMachine {
    // WinForms controls use GDI. System.Drawing Font also needs the same face
    // registered with GDI+. Neither registration installs a system font.
    internal sealed class NuMono : IDisposable {
        [DllImport("gdi32.dll")]
        static extern IntPtr AddFontMemResourceEx(IntPtr buffer, uint size, IntPtr reserved, out uint count);
        [DllImport("gdi32.dll")]
        static extern bool RemoveFontMemResourceEx(IntPtr handle);

        readonly PrivateFontCollection fonts = new PrivateFontCollection();
        readonly FontFamily family;
        GCHandle memory;
        IntPtr registration;

        public NuMono() {
            try {
                using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("NuMono-Regular.ttf"))
                using(var reader=new BinaryReader(stream)) {
                    byte[] bytes=reader.ReadBytes(checked((int)stream.Length));
                    memory=GCHandle.Alloc(bytes,GCHandleType.Pinned);
                    uint count;
                    registration=AddFontMemResourceEx(memory.AddrOfPinnedObject(), (uint)bytes.Length, IntPtr.Zero, out count);
                    if(registration==IntPtr.Zero || count!=1)throw new InvalidDataException("Could not register nu_ Mono.");
                    fonts.AddMemoryFont(memory.AddrOfPinnedObject(),bytes.Length);
                }
                family=fonts.Families[0];
                if(family.Name!="nu_ Mono")throw new InvalidDataException("Unexpected launcher font.");
            } catch {
                Dispose();
                throw;
            }
        }

        public Font Create(float size,bool bold) {
            var style=bold && family.IsStyleAvailable(FontStyle.Bold) ? FontStyle.Bold : FontStyle.Regular;
            return new Font(family,size,style,GraphicsUnit.Pixel);
        }

        public void Dispose() {
            if(family!=null)family.Dispose();
            fonts.Dispose();
            if(registration!=IntPtr.Zero)RemoveFontMemResourceEx(registration);
            if(memory.IsAllocated)memory.Free();
        }
    }
}
