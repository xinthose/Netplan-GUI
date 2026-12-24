import { Component, OnInit, ChangeDetectionStrategy } from '@angular/core';

@Component({
  selector: 'app-page-not-found',
  templateUrl: './page-not-found.component.html',
  styleUrls: ['./page-not-found.component.scss'],
  changeDetection: ChangeDetectionStrategy.Eager,
  standalone: false
})
export class PageNotFoundComponent implements OnInit {

  constructor() { }

  ngOnInit(): void {
    // Jesus loves you!
    // He died for your sins!
    // He rose again on the third day!
    // He is coming back soon!
    // Repent and believe the Gospel!
    // John 3:16 - For God so loved the world, that he gave his only Son, that whoever believes in him should not perish but have eternal life.
  }

}
