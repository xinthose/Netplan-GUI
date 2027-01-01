import { AppModule } from '../app.module';
import { ComponentFixture, TestBed } from '@angular/core/testing';

import { NetworkComponent } from './network.component';

describe('NetworkComponent', () => {
  let component: NetworkComponent;
  let fixture: ComponentFixture<NetworkComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AppModule]
    })
    .compileComponents();
  });

  beforeEach(() => {
    fixture = TestBed.createComponent(NetworkComponent);
    component = fixture.componentInstance;
    spyOn(component, 'refreshNetwork').and.resolveTo();
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  function submitButton(formIndex: number): HTMLButtonElement {
    fixture.detectChanges();
    return fixture.nativeElement.querySelectorAll('form button[type="submit"]')[formIndex];
  }

  for (const [index, name] of (['Eth0Form', 'Eth1Form'] as const).entries()) {
    it(`allows valid MAC edits with DHCP and requires a static address without it on ${name}`, () => {
      const form = component[name];
      form.patchValue({ enabled: true, dhcp: true });
      expect(submitButton(index + 1).disabled).toBeTrue();
      form.patchValue({ mac: '02:00:00:00:00:01' });
      expect(submitButton(index + 1).disabled).toBeFalse();
      form.patchValue({ dhcp: false });
      expect(submitButton(index + 1).disabled).toBeTrue();
      form.patchValue({ enabled: false, dhcp: false });
      expect(submitButton(index + 1).disabled).toBeFalse();
    });
  }

  it('shows the Wi-Fi address grid independently of Bridge and requires addresses only when enabled', () => {
    component.WiFiForm.patchValue({ enabled: true, ssid: 'test' });
    expect(submitButton(3).disabled).toBeTrue();
    expect(fixture.nativeElement.querySelectorAll('form')[3].querySelector('kendo-grid')).toBeTruthy();
    component.wifiGridData = [{ guid: "test", address: "192.0.2.1", cidr: 24 }];
    component.WiFiForm.patchValue({ addresses: ["192.0.2.1/24"] });
    expect(submitButton(3).disabled).toBeFalse();
    component.WiFiForm.patchValue({ enabled: false });
    expect(submitButton(3).disabled).toBeFalse();
  });

  it('requires an enabled bridge with a static address', () => {
    expect(submitButton(0).disabled).toBeTrue();
    component.BridgeForm.patchValue({ enabled: true, mac1: '02:00:00:00:00:01', mac2: '02:00:00:00:00:02' });
    expect(submitButton(0).disabled).toBeTrue();
    component.bridgeGridData = [{ guid: 'test', address: '192.0.2.1', cidr: 24 }];
    component.BridgeForm.patchValue({ addresses: ['192.0.2.1/24'] });
    expect(submitButton(0).disabled).toBeFalse();
  });
});
