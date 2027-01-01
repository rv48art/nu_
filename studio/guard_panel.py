# SPDX-License-Identifier: GPL-3.0-or-later
"""Local antivirus panel. Run as the signed-in user and keep the UI responsive."""
from pathlib import Path
import json
import sys
import os
import re
import vpn_status
from actions import launch
from PySide6.QtCore import QProcess, QTimer
from PySide6.QtWidgets import QGridLayout,QPlainTextEdit,QFileDialog,QMessageBox

WINDOWS = sys.platform == 'win32'
if WINDOWS:
    import windows_host
COMMAND='/usr/local/bin/nu-guard'
IDLE=QProcess.ProcessState.NotRunning

class GuardPanel:
    def __init__(self,parent,box,button,label,scroll):
        self.parent=parent
        v,h=parent.panel('nu_ Guard','')
        h.addWidget(button('Security',lambda:parent.page(6),'flat'))
        h.addWidget(button('Windows Update' if WINDOWS else 'Update now',self.update,'','Updates',20))
        self.refresh_button=button('Refresh',self.refresh)
        h.addWidget(self.refresh_button)
        body,main=box(True,gap=16)
        card,stack=box(True,'inner',20,13)
        line,bar=box(False)
        bar.addWidget(label('WINDOWS SECURITY' if WINDOWS else 'ANTIVIRUS.NU',12,'ui',700))
        bar.addStretch()
        self.stamp=label('LOCAL  /  WINDOWS' if WINDOWS else 'LOCAL  /  CLAMAV',12,'muted',600)
        bar.addWidget(self.stamp)
        stack.addWidget(line)
        self.headline=label('Checking file protection…',22,'text',700)
        self.headline.setWordWrap(True)
        stack.addWidget(self.headline)
        self.fields={}
        grid=QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(9)
        fields = windows_host.PROTECTION_FIELDS if WINDOWS else [
                                       ('watch','File watcher'),('engine','Engine'),
                                       ('database','Definitions'),('published','Published'),
                                       ('last_signatures','Signature check'),('last_engine','Engine check'),
                                       ('automatic','Update timers'),('loaded','In memory')]
        for i,(key,title) in enumerate(fields):
            row,col=divmod(i,2)
            cell=label('Checking…',14,'text',600)
            cell.setWordWrap(True)
            grid.addWidget(label(title,14,'muted'),row,2*col)
            grid.addWidget(cell,row,2*col+1)
            self.fields[key]=cell
        grid.setColumnStretch(1,1)
        grid.setColumnStretch(3,1)
        stack.addLayout(grid)
        note=label('Windows Security Center reports the active antivirus and its signature status. Check the provider app for its last scan.'
                   if WINDOWS else 'On-access scanning covers /home and /media up to 100 MiB per file. '
                   'Signature checks run every four hours and engine checks run daily when online.',13,'muted')
        note.setWordWrap(True)
        stack.addWidget(note)
        self.warning=label('',14,'text',600)
        self.warning.setWordWrap(True)
        self.warning.hide()
        stack.addWidget(self.warning)
        main.addWidget(card)
        self.vpn_card,self.vpn_box=box(True,'inner',18,9)
        self.vpn_box.addWidget(label('VPN   /   WIREGUARD',12,'ui',700))
        self.vpn_state=label('Checking the local network…',18,'text',650)
        self.vpn_state.setWordWrap(True)
        self.vpn_state.setAccessibleName('VPN status')
        self.vpn_box.addWidget(self.vpn_state)
        self.vpn_note=label('Import a provider file in WireGuard. Review the handshake, allowed IPs and DNS. Guard checks WireGuard and Windows VPN only.'
                            if WINDOWS else 'Import a provider .conf file locally. Choose the saved profile from the network menu to connect.',13,'muted')
        self.vpn_note.setWordWrap(True)
        self.vpn_box.addWidget(self.vpn_note)
        self.vpn_feedback=label('',14,'text',600)
        self.vpn_feedback.setWordWrap(True)
        self.vpn_feedback.hide()
        self.vpn_box.addWidget(self.vpn_feedback)
        controls,buttons=box(False)
        self.wg_button=button(self.client_label(),self.open_wireguard,'primary')
        self.net_button=button('VPN settings' if WINDOWS else 'Connections',
                               lambda:launch(parent,'VPN settings' if WINDOWS else 'Network'))
        buttons.addWidget(self.wg_button)
        buttons.addWidget(self.net_button)
        buttons.addStretch()
        self.vpn_box.addWidget(controls)
        main.addWidget(self.vpn_card)
        self.network=QProcess(parent)
        self.network.finished.connect(self.network_result)
        self.network.errorOccurred.connect(lambda *_:self.vpn_state.setText(vpn_status.UNKNOWN))
        self.client=QProcess(parent)
        self.client.finished.connect(self.client_result)
        self.client.errorOccurred.connect(lambda *_:self.client_error())
        self.vpn_timeout=QTimer(parent)
        self.vpn_timeout.setSingleShot(True)
        self.vpn_timeout.timeout.connect(self.client_timeout)
        line,bar=box(False)
        bar.addWidget(label('Local scan',21,'text',700));bar.addStretch()
        if WINDOWS:
            self.open_security=button('Open Windows Security',lambda:launch(self.parent,'Windows Security'),'primary','Guard',20)
            bar.addWidget(self.open_security)
        else:
            self.cancel=button('Stop',self.stop)
            self.cancel.hide()
            self.folder=button('Scan folder',lambda:self.choose(True),'','Files',18)
            self.file=button('Scan file',lambda:self.choose(False),'primary','Guard',20)
            for item in (self.cancel,self.folder,self.file):bar.addWidget(item)
        main.addWidget(line)
        self.summary=label('Open your active antivirus provider to check for updates or start a scan.'
                           if WINDOWS else 'Choose a file or folder. Files stay on this computer.',15,'text',600)
        self.summary.setWordWrap(True)
        main.addWidget(self.summary)
        self.details=QPlainTextEdit()
        self.details.setAccessibleName('Local scan details')
        self.details.setReadOnly(True)
        self.details.setMaximumBlockCount(140)
        self.details.setStyleSheet('font-size:13px;padding:10px')
        self.details.setMinimumHeight(96);self.details.setMaximumHeight(155)
        self.details.hide()
        main.addWidget(self.details)
        hint=label('Your antivirus provider manages scan schedules, exclusions and actions after a detection.'
                   if WINDOWS else 'Manual checks cover regular files up to 256 MiB. Archive, time and recursion limits apply. '
                   'A blocked file can also mean insufficient permissions. Leave flagged files closed. '
                   'Guard never deletes files automatically.',13,'muted')
        hint.setWordWrap(True)
        main.addWidget(hint)
        main.addStretch()
        v.addWidget(scroll(body),1)
        self.query=QProcess(parent)
        self.deadline=QTimer(parent)
        self.deadline.setSingleShot(True)
        self.deadline.timeout.connect(self.query_expired)
        self.query.finished.connect(self.report)
        self.query.errorOccurred.connect(lambda *_:self.unavailable())
        self.job=QProcess(parent)
        self.job.readyReadStandardOutput.connect(self.output)
        self.job.finished.connect(self.done)
        self.job.errorOccurred.connect(self.error)
        self.timer=QTimer(parent)
        self.timer.timeout.connect(self.visible_refresh);self.timer.start(60000)
        self.cancelled=False

    def client_label(self):
        if not WINDOWS:return 'Import WireGuard'
        return 'Open WireGuard' if windows_host.wireguard_path().is_file() else 'Install WireGuard'

    def client_timeout(self):
        if self.client.state()!=IDLE:
            self.client.kill()
            self.client_error()

    def client_error(self):
        self.vpn_timeout.stop()
        self.wg_button.setEnabled(True)
        self.vpn_feedback.setText('Could not verify or open WireGuard. Check the signed installer in the VPN folder.'
                                  if WINDOWS else 'Import unconfirmed. Check Connections before retrying. Use a private, local .conf without hooks.')
        self.vpn_feedback.show()

    def open_wireguard(self):
        if self.client.state()!=IDLE:return
        if not WINDOWS:
            filename=QFileDialog.getOpenFileName(self.parent,'WireGuard provider profile',str(Path.home()),'WireGuard (*.conf)')[0]
            if not filename:return
            answer=QMessageBox.question(self.parent,'Save WireGuard profile',
                'Only import a profile from a provider you trust. NetworkManager will store the key locally for your account. '
                'Automatic connection stays off. A live session loses this profile at shutdown. Continue?',
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)
            if answer!=QMessageBox.StandardButton.Yes:return
        self.vpn_feedback.setText('Checking the WireGuard publisher…' if WINDOWS else 'Saving the profile in NetworkManager…')
        self.vpn_feedback.show()
        self.wg_button.setEnabled(False)
        self.vpn_timeout.start(60000)
        if WINDOWS:
            self.client.start(sys.executable,['-IB',str(Path(windows_host.__file__).resolve()),'--wireguard'])
        else:
            self.client.start(sys.executable,['-IB',str(Path(vpn_status.__file__).resolve()),'--import'])
            self.client.write(os.fsencode(filename))
            self.client.closeWriteChannel()

    def client_result(self,rc,how):
        self.vpn_timeout.stop()
        self.wg_button.setEnabled(True)
        if rc or how!=QProcess.ExitStatus.NormalExit:return self.client_error()
        if WINDOWS:
            self.vpn_feedback.setText('Use Import tunnel(s) from file in WireGuard. Select Refresh after activation.'
                if windows_host.wireguard_path().is_file() else 'Complete Windows setup, then select Refresh to open WireGuard.')
        else:
            try:
                saved=json.loads(bytes(self.client.readAllStandardOutput()))['saved']
                if not re.fullmatch('nu-wg[0-9]{1,3}',saved):raise ValueError()
            except (TypeError,KeyError,ValueError):
                return self.client_error()
            self.vpn_feedback.setText('Saved '+saved+' with auto-connect off. Choose it in the network menu when ready.')
        self.vpn_feedback.show()
        self.refresh()

    def network_result(self,rc,how):
        if rc or how!=QProcess.ExitStatus.NormalExit:
            self.vpn_state.setText(vpn_status.UNKNOWN)
            return
        try:
            self.vpn_state.setText(vpn_status.describe(json.loads(bytes(self.network.readAllStandardOutput())),False))
        except (ValueError,TypeError):
            self.vpn_state.setText(vpn_status.UNKNOWN)

    def query_expired(self):
        if self.query.state()!=IDLE:
            self.query.kill()
            self.unavailable()

    def visible_refresh(self):
        if self.parent.pages.currentIndex()==7:self.refresh()

    def refresh(self):
        if self.query.state()!=IDLE:return
        self.refresh_button.setEnabled(False)
        self.deadline.start(35000)
        self.vpn_state.setText('Checking the local network…')
        self.stamp.setText('CHECKING…')
        if WINDOWS:
            self.wg_button.setText(self.client_label())
            command,*args=windows_host.security_command()
            self.query.start(command,args)
        else:
            self.query.start(COMMAND,['--json'])
            if self.network.state()==IDLE:
                self.network.start(sys.executable,['-IB',str(Path(vpn_status.__file__).resolve()),'--status'])

    def unavailable(self):
        self.deadline.stop()
        self.refresh_button.setEnabled(True)
        self.stamp.setText('UNAVAILABLE')
        if WINDOWS:self.vpn_state.setText(vpn_status.UNKNOWN)
        self.headline.setText('Cannot confirm protection. Check your provider in Windows Security.' if WINDOWS else 'Cannot confirm protection. Run nu-guard in Terminal.')
        for cell in self.fields.values():cell.setText('Unknown')

    def report(self,rc,how):
        self.deadline.stop()
        self.refresh_button.setEnabled(True)
        if rc or how!=QProcess.ExitStatus.NormalExit:return self.unavailable()
        try:
            d=json.loads(bytes(self.query.readAllStandardOutput()))
            if WINDOWS:
                ok,values=windows_host.protection(d)
                self.vpn_state.setText(vpn_status.describe(d.get('network'),True))
                _,rows=windows_host.system_checks(d,windows_host.secure_boot())
                self.stamp.setText('CURRENT' if all(row[1] for row in rows[1:]) else 'REVIEW')
                self.headline.setText(values['provider']+' is active' if ok else 'Review antivirus protection in Windows Security')
                for k,cell in self.fields.items():cell.setText(values[k])
                return
            if not all(type(d[key]) is bool for key in ('ok','watching','running','automatic','current','engine')):
                return self.unavailable()
            values=dict(watch='Active' if d['watching'] and d['running'] else 'Review required',
                engine='ClamAV '+d['installed']+' LTS',
                database=str(d['daily'] or 'Unknown'),published=d['published'],
                automatic='Enabled' if d['automatic'] else 'Review required',
                loaded=(d['loaded']+'  /  '+str(d['active_database'])) if d['running'] else 'Starting or unavailable',
                last_signatures=d['last_signatures'],last_engine=d['last_engine'])
            self.stamp.setText('CURRENT' if d['ok'] else 'REVIEW')
            self.headline.setText(d['info'])
            notes=[]
            if d.get('last_detection'):
                label='Possible threat' if 'last_limit' in d else 'Detection or scan limit'
                notes.append(label+' · '+d['last_detection'])
            if d.get('last_limit'):notes.append('Scan incomplete · '+d['last_limit'])
            if d.get('last_unclassified'):notes.append('Earlier alert · '+d['last_unclassified'])
            self.warning.setVisible(bool(notes))
            if notes:
                self.warning.setText('  /  '.join(notes)+
                    '. Leave affected files closed. Review the local log with sudo journalctl -u nu-watch -u nu-scanner.')
            for k,cell in self.fields.items():cell.setText(values[k])
        except (TypeError,KeyError,ValueError):
            self.unavailable()

    def update(self):
        if WINDOWS:return launch(self.parent,'Updates')
        ok=QProcess.startDetached('/usr/bin/xfce4-terminal',
            ['--title=nu_ Guard updates','--hold','-x','/usr/bin/sudo',COMMAND,'--update'])
        if not (ok[0] if isinstance(ok,tuple) else ok):
            QMessageBox.warning(self.parent,'Update now','Run sudo nu-guard --update in Terminal.')
        else:
            self.headline.setText('Follow the Terminal prompt, then refresh to check both updates.')

    def choose(self,folder):
        if self.job.state()!=IDLE:return
        home=str(Path.home())
        if folder:
            filename=QFileDialog.getExistingDirectory(self.parent,'Scan a folder',home)
        else:
            filename=QFileDialog.getOpenFileName(self.parent,'Scan a file',home)[0]
        if filename:self.start(filename)

    def start(self,path):
        if self.job.state()!=IDLE:return
        self.cancelled=False
        self.details.clear();self.details.show()
        self.busy(True)
        self.summary.setText('Scanning locally…')
        self.job.start(COMMAND,['--',str(path)])

    def busy(self,flag):
        self.cancel.setVisible(flag)
        self.file.setEnabled(not flag)
        self.folder.setEnabled(not flag)

    def stop(self):
        self.cancelled=True
        if self.job.state()!=IDLE:self.job.kill()

    def output(self):
        block=bytes(self.job.readAllStandardOutput()).decode('utf8','replace')
        if block:self.details.appendPlainText(block.rstrip())

    def error(self,err):
        if err==QProcess.ProcessError.FailedToStart:
            self.busy(False)
            self.summary.setText('Could not start the scanner. Refresh to check the engine.')

    def done(self,rc,how):
        self.busy(False)
        self.output()
        if self.cancelled:message='Scan stopped. Coverage is incomplete.'
        elif how!=QProcess.ExitStatus.NormalExit:message='Scan interrupted. Retry after checking the engine.'
        elif rc==1:message='Detection reported. Leave flagged files closed and review the details.'
        elif rc==0:message='No detections in the files checked. Review skipped items below.'
        else:message='Scan incomplete. Review blocked files, scan limits and engine status.'
        self.summary.setText(message)
